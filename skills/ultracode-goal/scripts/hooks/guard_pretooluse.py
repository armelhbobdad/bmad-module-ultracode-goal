#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.16"
# dependencies = []
# ///
"""UltraCode-Goal PreToolUse guard (Claude Code hook).

Enforces invariants that must NOT live in memory (context, not enforcement):
  1. No `git commit`/`git push` while on a protected branch. The branch is read
     from the hook event's `cwd`, i.e. the session's working directory, NOT the
     repository the command targets, so a `cd /other/repo && git commit` is
     denied while the session's own repo sits on a protected branch. Deliberate
     for now (it errs toward denying), but it is the reason a legitimate commit
     in an unrelated checkout can be refused.
  2. No `git commit` until a "tests-ran" marker exists for the current story.
     A `git commit --dry-run` meets this check and every other commit check,
     as a commit does: preflight step 5's probe relies on that, since with no
     story set a guard the session runs refuses it here
     (references/preflight.md).
  3. Marker freshness: no `git commit` unless that marker carries a
     `baseline=<sha>` line matching, character for character, the SHA the story
     recorded when it started. A bare existence check accepts a marker replayed
     from an earlier code state; this ties the marker to the story it claims to
     be green for. Both values are READ from disk (two file reads, no git call)
     and neither is recomputed, so a story spanning several commits stays valid
     after HEAD moves. Fail closed: a marker with no `baseline=` line, or an
     unreadable baseline file, denies.
  4. No `git commit` while the staged index is empty (a commit that captures no
     work), or while the staged-index probe cannot answer (fail closed). An
     intent-to-add entry (`git add -N`, which Execute's step 2 makes for a
     story's new files) is no staged work here. Then, no `git commit` while
     the index holds any intent-to-add entry, or while that probe cannot
     answer (fail closed): a commit leaves such an entry out while the index
     keeps it (over a path HEAD holds, it deletes HEAD's file), and
     `git show :<path>` reads it as an empty blob. The deny names each entry.
  5. Un-skip proof: in production (an atdd-checklist for the current story is on
     disk), no `git commit` while the STAGED CONTENT of any acceptance-test file
     that checklist enumerates still contains `test.skip(`. The files are the
     ones its `generatedTestFiles` frontmatter lists; only a checklist with no
     such list, or one naming no JS/TS test file, is scanned whole for
     test-file paths. A list that cannot be read as a list denies. This reads
     the blob being committed, not a diff, so it also catches a story's first
     commit, where there is no prior blob to compare against. It runs after
     invariant 4, so it never reads an intent-to-add entry's empty blob.
  6. Cross-Session Recall, claude-mem: while a run latch (.mem-state.json) is
     present, every claude-mem MCP call (the plugin form and both bare-server
     forms, an MCP resource read or listing on a claude-mem server, and a
     resource listing that names no server, which lists them all) and every
     reach into .claude-mem is denied, whatever the latch's version (v1 or
     v2) or colour. There is no green path: UCG no longer uses claude-mem.
     With no latch, the user's own claude-mem usage is never touched.
     Accepted residual, as for the store below: a search of a folder above
     .claude-mem (a Grep, a `grep -r` or a `**` glob from the home folder).
  7. Cross-Session Recall, local run store and latch file: while a run latch
     is present, a tool call of the model's that names the latch, but a read
     with the Read, Grep or Glob tool, or names the store the latch names, is
     refused: by its path, or the latch by its file name, in the spellings
     the guard reads, as a session names one by mistake. A call that reaches
     either without naming it, by mistake or not, is not seen (the accepted
     residual below); against a spelling built to get around them the rules
     are best effort, and a script the session writes and then runs is not
     seen at all: they are no sandbox.
     The latch is that of the checkout the calling session's run was launched
     in. The protection of the latch file covers more than that one: the latch
     of every checkout a run of the current segment was launched in
     (_latches_beside), whoever calls, so that no session writes or removes the
     latch of another checkout's run. The store part stays with the own latch.
     - The latch file, whatever the latch holds: a Write, Edit, MultiEdit or
       NotebookEdit call that names the latch path is denied, and so is a Bash
       segment that names it, by path or by its file name on its own
       (_names_file_name), where a command bash runs names it, a read
       included (_named_by_bash, as for UCG's records below). Read, Grep
       and Glob are left alone: they are how a session reads the latch, and
       Finalize reads it with the Read tool.
     - The store, when the latch names a usable store path: a Read, Grep,
       Glob, Write, Edit, MultiEdit, NotebookEdit or Bash call that names that
       path is denied.
     Both read a Bash command as written and with its line continuations
     taken out (_joined_lines), each without each heredoc body the guard can
     tell bash only hands to a `cat` or `tee` that leads its simple command,
     as data (_without_heredoc_data, whose section comment lists the
     conditions); every other body is read as commands.
     A Bash segment is exempt from both only when it runs this skill's own
     scripts/mem_recall.py or scripts/mem_observation.py, by path, as
     `uv run <path> ...` or `python <path> ...`, or, on a repository a
     segment launch pinned (Kernel start form, below), in the kernel start form,
     `<start path> -I -S -B <path> ...`, the recorded start path its first
     word, with no redirection, command substitution or wrapper, in a
     command that changes no environment or command lookup. So only
     mem_recall.py changes the latch: `latch` writes it, and `unlatch`
     removes it when it carries the caller's run_id.
     Accepted residual, stated like the exec-wrapper one below: indirection
     (for the store, a `cd` then a relative path; a glob that matches a
     symlink on the way to it or a folder before that symlink, such as the
     `[H]` or `?` in `cat [H]/.ultracode-goal/recall/*` after `ln -s ~ H`,
     or the `d*` in `cat d*/H/.ultracode-goal/recall/*` with H such a link
     in d, a brace group in a word longer than _BRACE_WORD_CAP counting as
     such a glob; and a `..` that climbs back over a symlink, as in
     `cat L/../recall/*` with L a link to the store. Each at any length: the
     guard expands no glob against the file system, and resolves the links a
     path spells only after abspath has applied its `..` steps to the path
     as written. For both, a variable holding part of the path or the name,
     a script that names the store or the latch in its contents, whether a
     file tool or a heredoc fed to `cat` or `tee` wrote it), commands on an
     ancestor directory (a search that walks into it, such as `find . -name
     '*.json' -delete`, but for one whose glob spells one of their names as
     below, removing the implementation artifacts folder or one
     above it, `rm -rf _bmad-output`, a `git clean -fdx` or a `git stash
     --all`), repo-wide
     searches that reach a store inside the workspace, the interpreter `uv`
     or `python` resolves to, with the configuration it reads (in the kernel
     start form, the interpreter at the recorded start path, whatever that
     path resolves to when the call runs, and what it loads: the call starts
     it by that absolute path with `-I -S -B`, so no `.python-version` or
     `uv.toml` steers it, and nothing of it is hashed or pinned), and a pinned
     call itself: the exemption checks the script's path, not its arguments,
     so a model that ignores the deny note can still run `latch` or
     `unlatch` on its own.
  Accepted residual for 6 and 7, on time: while a latch is present they
  resolve the symlinks of every path a call names, and nothing bounds that
  short of Claude Code's hook timeout. _MAX_LONG_LOOKUPS caps the names
  realpath is handed for one path longer than _MAX_RESOLVED, not the names
  inside the targets of the links it follows (some 2,000 in a target on
  Linux, looked up again by each stretch), nor a call that names many paths
  (many words, or the variants of a brace group). With such links behind a
  folder some 2,000 levels deep, where each lookup is slow, a crafted call
  can keep the guard past the timeout. Preflight arms the guard with
  "onFailure": "block", so Claude Code then refuses the call: a stall, not a
  way past the guard.
  Invariants 6 and 7 count a present latch as a live run: the guard reads no
  clock and detects no dead run, so a latch a dead run left behind keeps
  denying until the next Stage 1 replaces it or the user deletes it by hand.
  Every deny a latch causes names the latch path and ends with a note for the
  person: a latch left behind is theirs to delete by hand, and the model must
  not try to remove it.

Hook contract (reads one JSON object on stdin):
  in : {tool_name, tool_input:{command,...}, cwd, ...}
  out: exit 0 + JSON {hookSpecificOutput:{hookEventName,permissionDecision,
       permissionDecisionReason}} where permissionDecision is "deny" to block.
  Defensive fallback: also exit 2 with the reason on stderr (older clients
  honor exit-code-2-blocks even when they ignore the JSON).
  Exit codes: 0 (allow, silent) or 2 (deny), never another. An error the
  guard raises while deciding (an event that is not a JSON object, a Bash
  tool_input that is not one, JSON nested past Python's recursion limit, or
  any other) denies the call and names the error, rather than ending the
  hook with no decision, which Claude Code reads as no objection.
  The event is read from stdin as bytes and decoded as UTF-8, whatever the
  locale's codec ("Hook input and the locale" below).

This hook is invoked standalone from settings.local.json. It MUST stay fully
self-contained: no sibling imports (the shared library lib/mem_common.py et al.
are NOT imported).

Start-time self-check: the segment launch arms the guard in the kernel start
form, `<start path> -I -S -B <skill-root>/scripts/hooks/guard_pretooluse.py
<common dir>`, each path as a kernel call writes it, the git common dir of the
repository it pinned being the hook's one argument, the armed scalar, which
the guard reads in place of the hook input's working folder. Before it decides
on any call, the guard started so on a repository that holds a pin witness
(its fenced copy of lib/pin_common.py's has_pin) refuses the call, exit 2,
unless it runs isolated with no site (`sys.flags.isolated`,
`sys.flags.no_site`) on the recorded interpreter: the real path of
`sys.executable` is the real path of the start path the current segment's
record holds in its latest entry that has one, read through its fenced copy of
the record resolver, lib/ucg_records.py. The current segment is the latest
segment folder that holds a readable record (a regular file that opens and
reads), as the pin library reads it: a folder with no record, or with one that
cannot be read, is skipped. Its reason names each comparison that failed and
the way out, `uv run --no-config <skill-root>/scripts/rearm.py` typed in a
terminal, the skill root as `shlex.quote` writes it, spelled as below
(_quoted). Started in 8.0.0's command form, with no argument, and where no
segment record holds a start path, it runs no self-check. On native Windows it
lets the call through before all of this. On a Python below the tested range,
`>=3.11,<3.16` as its fenced copy of lib/start_check.py's range holds it,
which cannot evaluate this file's annotations, it refuses every call, exit 2,
right after that, before it reads anything: its reason names the version, the
range, `rearm.py` as above, and the command that installs a Python inside the
range. That holds from Python 3.8: the file holds an assignment expression,
new in 3.8, so below that it cannot compile and the check never runs; Claude
Code's `onFailure` block then refuses every call with Python's own error.

Kernel start form: armed so on a repository that holds a pin witness, the
guard judges by the repository its armed scalar names, whatever working
folder the hook input gives, and it refuses, exit 2, with a rule id of the
kernel-form class:
  - a Bash command that runs a top-level kernel script (KERNEL_SCRIPTS) in
    any form but the kernel start form, the whole command one simple command
    whose words are the recorded start path, `-I -S -B` and the script's path
    in this skill's scripts folder, then its arguments (_exact_kernel_call),
    with no environment assignment, other statement, pipeline, subshell,
    function or rebinding text (G-kernel-form-02). The command is read as
    bash reads it, or refused (_exact_words): each backslash-newline pair is
    taken out where bash takes it out, only bash's blanks are trimmed around
    it, and a line break or carriage return left, a `#` that starts a word
    outside quotes, or a `$` or backquote outside single quotes refuses it,
    so every word is literal text bash runs with as the guard read it. An
    ASCII digit right after a character past ASCII, inside quotes or out,
    refuses it too (_digit_after_wide); the word passes spelled with an empty
    quote pair between the two (`项目''2`, _spelled), which bash reads as the
    same text in every locale, and the deny names each word that holds such a
    pair, the character, the digit and the spelled word (_digit_pairs_text).
    A word of the call, from the script's path on, that holds an expansion (a
    `$` or a backquote outside single quotes, or a bare `~`, `*`, `?`, `[` or
    `{`) is named in the deny too, as written, with the way out: the command's
    words written out in full (_expansion_text).
    The deny prints the accepted command, the start path and the script's
    path as `shlex.quote` writes them, each such pair spelled so (_quoted), as
    every command the guard prints for a session or the operator is. A script given by a relative path, by its bare name or after
    a `cd`, and one in the `_bmad/ucg/ultracode-goal/scripts/` copy, are
    found by their file names, so they are refused too;
  - a Bash command that runs a script under scripts/hooks/, in any form
    (G-kernel-form-03): Claude Code starts the hooks, and a test run
    exercises one. A glob word of a kernel call, such as `*`, may match such
    a script's name, so this deny names the expansions of a kernel call too;
  - a Bash command that repeats a kernel call whose handoff slot is fresh and
    not taken yet (G-kernel-form-04): for each call it lets through, in the
    kernel start form, of a script that takes a slot (_HANDOFF_SCRIPTS), the
    guard writes the session id, tool call id and agent id of its hook input
    to `runs/handoff/<pid>-<start time>-<command hash>.json` under the state
    root, keyed by the `claude` process CLAUDE_PID names and by the command's
    words from the script path onward, and that script takes it (_hand_off,
    whose section comment says what happens where no slot can be written).
    The deny says to run the call again and when.
  Where no segment folder holds a readable record with a start path, the
  kernel-form rule fails closed: it refuses every Bash command that runs a
  top-level kernel script but two (_NO_START_SCRIPTS), each in the kernel
  start form on the start path the guard's own hook command names
  (_no_start_gate): preflight, whose segment launch, due there, writes a
  record, and resolve_write.py, which records the operator's entry such a
  launch may wait for. It names preflight's call as the way out; where the
  pin library reads the pin pair as broken (the fenced copy of
  pin_pair_sound), it names first the way out the pin library gives for a
  broken pin (BROKEN_PIN_WAY_OUT), a broken-state ruling, the one entry that
  lets a launch write over such a pair: the step of
  `/ucg-resolve` that writes that ruling (resolve_step), with the line the
  operator appends to the step log in a terminal outside the session only
  where this guard can write no handoff slot for that step. It never falls
  back to 8.0.0's rules on a pinned repository.
  The three install-time scripts (merge_config.py, merge_customization.py,
  merge_help_csv.py) are no kernel scripts and still start with `uv run`.
  What "runs" means is read toward the deny (_scripts_run, whose section
  comment says how). Accepted residual: a link or a copy of a kernel script
  under another name, a name the command does not hold whole (one built at
  run time, or read from a file), and a program that starts one from a
  command it reads elsewhere (a git alias, a script the worker wrote); and
  on the deny side, a command that names a kernel script's file name and
  starts a runner is refused even where the name is only data (a linter run
  on it through `uv run`), but for `npm`, `pnpm`, `yarn` and `bun run`, which
  count for their own simple command alone, and so are a glob that could match one in a folder
  that could be the scripts folder (`uv run pytest *.py`) and a project's own
  script that bears a kernel script's file name. The git the guard's git calls
  start is then the `git` path the armed repository's current segment record
  holds in its latest entry that has one, when it can start, else the one
  PATH gives (git_path, below the fenced git_call copy). With no pin witness,
  or started in 8.0.0's command form, none of this applies, and the guard
  keeps 8.0.0's rules and PATH's git.

UCG's records (G-protected-record-01, its own section below): on a
repository a segment launch pinned, whatever its segment folders hold, the
guard takes its run values from the current segment's record under the
state root and finds that state root through pin copy 1, so it refuses a
call that names a path under the state root (the folder pin copy 1 names)
or under `<git common dir>/ucg/` itself, as a session names one by
mistake. A command that reaches either without naming it, by mistake or
not, is not seen (the stated limits below); against a spelling built to
get around it the rule is best effort, and a script the session writes
and then runs is not seen at all: it is no sandbox. It reads a path as
the latch rule reads the latch: as spelled, against the call's
working folder, `~`, the home and working-folder spellings and brace
expansion read as the store rule reads them, its links resolved where they
exist when the call is checked; and a name on its own counts, as the
latch's file name does (_record_names: the repository key, the state
root's own folder name, `.git/ucg/pin.json`, and `pin-history.jsonl` and
`run-history.jsonl` after a `/`). A glob names what a rule keeps, the latch
and the recall store too, where it can match it, a leading dot matched like
any other character and, in the pattern of a path test of find's and in
git's pathspecs, its `*` crossing `/`, and where its literal text holds a
distinctive part of the name: `mem-state`, `pin-history` or `run-history`
for a file, a kept folder's last two names or its last one with a `/` beside
it (`.git/ucg`, `ucg/`, `.ultracode-goal/recall`). So `'*mem-state*'` is
refused, and `'*.json'`, which names nothing kept, is not seen
(_glob_spells). It reads a word in the spellings of a closed list only: plain text, single and double quotes, backslash
escapes, `$'...'` (its escapes decoded, its text ending at a NUL) and
`$"..."`, line continuations (a command is read as written and with each
one taken out, _joined_lines), the `~` forms, brace lists and sequences
(a sign on either end and on the step, zero padding, as bash reads them),
and the globs `*`, `?`, `**` and bracket expressions (`[!...]`, `[^...]`,
the POSIX classes). A `**` matches any run of folders, as bash's
`globstar` reads it, crossing a folder led by a dot in every command,
since `dotglob` can be on where the command does not show it, and the
own `**` of many programs crosses one too. git reads a `*` of its
pathspecs itself (_GIT_STAR): in quotes or after a backslash in an
argument after its subcommand, but a message, a `*` crosses `/` and a
`**` crosses folders led by a dot, but the work tree's own `.git`, unless
an option, a setting or a variable moves the work tree or the repository
(_GIT_STAR_MOVED), which a `-C` to the call's own checkout or a folder
inside it, by a literal path, does not (_git_folder). A `*` counts as a program's own glob, a `**` of which
crosses no folder led by a dot, on a closed list of forms only
(_star_marks, _GLOB_PROGRAMS): in quotes in an argument of rg (with no
`--hidden`, `-.` or two of `-u` and `--unrestricted`), echo or printf, in
git's message, or in the body, under a quoted delimiter, of a heredoc
handed to python or node, in a command whose every simple command is led
by one of those, by git with a subcommand that runs no command, or by a
program that runs no text as code (_NO_CODE_PROGRAMS, which `test` and
`[` are not), with no here-string, subshell, group, substitution or
compound command, and no parameter expanded outside quotes but `$?`,
`$#`, `$$` and `$!`. It still counts where it spells a kept path without
crossing one. An escaped `\\*` is a literal under the same conditions, in
an argument of a program that globs none of its own (_LITERAL_PROGRAMS).
In a command that may hand text to a shell (`eval`, `bash -c`, a
here-string, heredoc or pipe into a shell, `env -S`, a wrapper before a
shell, `trap`, `mapfile -C`, a backquote, a command word the guard cannot
name, _hands_text_to_a_shell), each word is read a second time as that
shell reads it, its quotes removed and its globs then matched
(_inner_words), so `eval 'rm .git/"u"*/pin.json'` names pin copy 1, and
the text that shell runs is read as a command of its own
(_shell_payloads), _PAYLOAD_DEPTH levels down; a command that hands text
to a shell past that, or whose quoting does not parse where it may hand
text to one, is refused (_unread_hand_off). Every other
spelling counts as a path built at run time: extglob patterns, parameter,
arithmetic, command and process substitution, aliases and functions, and
history expansion. It refuses:
  - a Write, Edit, MultiEdit or NotebookEdit call whose path lies under
    either folder or holds one of those names;
  - a Bash command, other than one kernel call in the kernel start form
    (_exact_kernel_call), with a segment that names a path under either
    folder or holds one of those names where a command bash runs names it
    (_named_by_bash), a read included: bash has more ways to bind a name,
    run text as code or carry a path on to another command than any list of
    reads could rule out. The guard reads the command with one lexer that
    follows bash (_bash_lex), and lets a segment through only where no
    simple command, as bash cuts the command, names the path (it stands
    inside quotes, after an escape or in a comment) and the segment stands in
    no heredoc body, which bash hands to a command; where the lexer does not
    read the command exactly (a command or process substitution, arithmetic,
    a `${...}` whose body holds a quote, a backslash, a `$`, a backquote, a
    brace or a paren, a compound command's keyword or a group's brace where
    a command starts, an unquoted `(` or `)`, a `[[ ... ]]` that holds an
    operator other than `&&` and `||`, a heredoc that no delimiter line ends
    or whose body, under an unquoted delimiter, holds a `$`, a backquote or a
    backslash, an unclosed quote, or a character past ASCII right before an
    ASCII byte a GB18030, GBK or Big5 locale can take into it), it refuses.
    A heredoc body a known interpreter other than a shell runs is read for
    the paths it names, not for a change of what the commands after it run.
  The deny names the word that matched and the folder it reached, and the
  ways out: read a record with the Read tool, or list the records with the
  Glob tool (the guard leaves Read, Grep and Glob alone); carry text that
  names them in a file the Write tool wrote (`git commit -F <file>`, `gh pr
  create --body-file <file>`, `python3 <file>`), or change a source file
  with the Edit tool; UCG's kernel scripts, and the operator outside the
  session, write there.
  Stated limits, as for the recall store: a command that reaches either
  folder without naming it is not seen, by mistake or not. A command on a
  folder above them (moving or removing the checkout, the git common dir,
  the state root's base or its `repos` folder, `rm -rf
  ~/.ultracode-goal/repos`, or copying a folder over one of them; with the
  state root inside the checkout, `git clean -fdx` or `git stash --all`);
  a search that walks into them, but for one whose glob spells one of their
  names as above (`find . -name '*.json' -delete` from the
  checkout); a script the session writes and then runs; a path a program
  builds at run time (`rm -rf "$(git rev-parse --git-common-dir)/ucg"`,
  one from a variable, from what it reads, from an archive's members, from
  the contents of a folder it copies whole), and a path spelled in a way
  outside the closed list above, which counts as one; a path that
  spells neither kept folder nor one of those names (a relative path after
  a `cd` into a folder above them, or below a folder an option names (`env
  -C ~`, `tar -C ~`), that does not spell the key (a glob in its place,
  say); a `..` or a glob after a link that leads into them; a
  `pin-history.jsonl` or `run-history.jsonl` with no `/` in front, outside
  the kept folders (`find / -name run-history.jsonl -delete`)), though a
  path from `/` or `~` with a glob in place of the key still counts; and
  any tool other than the ones this guard reads (Bash, Monitor and the
  four file tools above).
  A path that takes more than _MAX_LONG_LOOKUPS lookups to resolve is
  refused as too long to check.

Attended steps (G-attended-step-01 to 03, their own section below): on a
repository a segment launch pinned, the guard refuses a call of
resolve_write.py, the script that records an operator's decision, from a
session the operator does not answer in: a call of an agent (its hook input
holds an agent_id), one of a session that a run of the current segment names
as headless, open or ended, and one of a session in mid-story, whose run is
open and whose latest story start has no outcome on record. Each deny names
the way out: the main session of an attended window, an attended session, the
end of the run or a new Claude Code session. They are decided before the
call's handoff slot is written, and no other call is asked about. A headless
session that is no UCG run carries no mark the guard could read, so it is not
refused; the section lists the other stated limits, and what becomes of records
that do not read.

Monitor: a Monitor call whose tool_input holds a `command` starts that
command in the shell Bash uses, so the guard reads it as a Bash command
for every rule above and below (_monitor_as_bash); a Monitor call with no
command (one that watches a WebSocket, `ws`) starts no shell and is let
through.

Hook input and the locale: the guard reads its input on stdin as bytes and
decodes it as UTF-8, which Claude Code always writes, whatever the locale's
codec (below Python 3.15, the stream's text would be the locale's, and an
event it could not decode read as no event). Input that is not UTF-8, empty
input, input that is not JSON and a JSON value that is not an object are
each refused in one line naming the cause, failing closed: Claude Code sends
every hook a JSON object. Below Python 3.15, a start under -I takes the
filesystem encoding from the locale's codec, and under one that is not
UTF-8 (GB18030, GBK, Big5, Big5-HKSCS, EUC-JP, Latin-9) neither the paths a
call names nor the ones UCG records read as written. On Linux and the other
POSIX systems that spell file names in that codec, the guard then starts
itself again in Python's UTF-8 mode (`-X utf8`), before it reads anything,
from the bytes of its own command line, its first word as it came
(_run_in_utf8_mode), and decides every call as under a UTF-8 locale. Only
where that start cannot run (no /proc/self/cmdline to read, or the start
fails) does it refuse every call, before it reads anything, in one line
naming the codec and the fix (encoding_problem): start Claude Code again
under a UTF-8 locale, typed in a terminal outside the session. Python 3.15
runs in UTF-8 mode by default and is never refused.

Bounded reads: the guard reads at most _READ_BOUND bytes, 4 MiB
(4,194,304 bytes), of any file or text a worker names: the hook input on
stdin, the story pointer, the tests-ran marker, the recorded baseline, the
acceptance-test checklist and the staged content of a test file it lists
(the run latch keeps its own 1 MiB cap, _LATCH_READ_CAP). A hook input
larger than that is refused, and a larger file is read as one that cannot
be read, each failing closed, so an input of any size still ends in a
decision inside the hook's timeout.

Config resolution, in one of two forms (see _kernel_values):
  Armed in the kernel start form, the guard takes the protected branches, the
  implementation-artifacts folder, TEA's test-artifacts root and the Epic
  branch prefix from the segment record of the repository its common-dir
  argument names, each from the latest entry whose `workflow_values` object
  holds it (the values a segment launch records from preflight's
  `--workflow-values`). It reads the two folders at their place in the
  checkout of the run the calling session belongs to, since the record holds
  those of the one checkout that was armed, and as recorded for a session of
  no run. It reads none of the four from its environment or from
  the hook input's working folder, so its hook command carries no environment
  assignment. A value the record lacks, or holds in another shape, and every
  value where no segment folder holds a readable record, reads as
  the default for the protected branches ("main,master") and the Epic branch
  prefix ("ultracode/epic-"), and as no folder for the two folders, which
  must be absolute paths: with no test-artifacts root the un-skip proof is
  out of scope (a note names the record), and with no implementation-
  artifacts folder the recall gate refuses a claude-mem call (naming the
  record) and the tests-ran check finds no marker.
  Armed in 8.0.0's form (no common-dir argument), or on a repository with no
  pin witness, it reads 8.0.0's values from its environment, all optional:
  ULTRACODE_PROTECTED_BRANCHES  comma-separated; default "main,master"
  ULTRACODE_IMPL_ARTIFACTS      dir holding run state (story id + markers);
                                else <cwd>/_bmad-output/implementation-artifacts
  ULTRACODE_TEST_ARTIFACTS      TEA test-artifacts root; arms the un-skip proof.
                                No default is derived here on purpose (see
                                _test_artifacts): unset means the check is out
                                of scope, never a deny.
  ULTRACODE_EPIC_BRANCH_PREFIX  the prefix the protected-branch deny names;
                                default "ultracode/epic-"
  In both forms the story id is read as 8.0.0 reads it, 8.0.0 arming no value
  for it:
  ULTRACODE_STORY_ID            current story id (blank counts as unset);
                                else read from <impl_artifacts>/.current-story
  Marker file checked: <impl_artifacts>/.tests-ran-<story_id>
  Baseline read:       <impl_artifacts>/.baseline-<story_id>, the SHA the story
                  recorded before any implementation. Compared as a verbatim,
                  whitespace-stripped string against the marker's `baseline=`
                  line: no `git rev-parse`, no short-SHA normalization, no
                  case-folding. Same <impl_artifacts> and same <story_id> the
                  tests-ran marker uses, deliberately, so there is one
                  resolution path rather than two that can drift apart.
  State latch checked: <impl_artifacts>/.mem-state.json (Cross-Session Recall),
                  read v1 or v2 by this file's own copy of lib/mem_common.py's
                  read_state() and latch_view(), so both read one latch the
                  same way (pinned by a parity test).
  Skill root:     this file's own location, <skill-root>/scripts/hooks/, so
                  the pinned recall scripts are <skill-root>/scripts/
                  mem_recall.py and mem_observation.py (see _pinned_scripts).
  Checklist read: <test_artifacts>/atdd-checklist-<story_id>.md, keyed by the
                  SAME story id the tests-ran marker uses (the id resolved by
                  _current_story). A story_key/story_id drift here would make
                  the un-skip proof silently inert, the worst failure mode a
                  deny guard has. The paths come from its `generatedTestFiles`
                  frontmatter, the list TEA's ATDD writes of the test files it
                  scaffolded (see _listed_test_files).
  Skip token matched: the literal `test.skip(`. That token is JS/Vitest-specific
                  (the Playwright/Vitest form TEA's ATDD generates, which is
                  web/JS-only today); a pytest or Go acceptance suite marks
                  skips differently and this check would not see them.
"""

import json
import sys

# This hook imports nothing from lib/ (module docstring), so it keeps its own
# copy of lib/native_windows.py's platform values and warning between the two
# fence lines below, line for line, and the parity test in
# test/test-native-windows.py compares the two.
# --- native_windows copy begin: lib/native_windows.py, line for line ---
# The values of sys.platform on native Windows, compared whole: a substring
# test would also match darwin, where UCG runs.
NATIVE_WINDOWS_PLATFORMS = frozenset({"win32", "cygwin", "msys"})
# What the guard says on native Windows, where the hooks let every call through.
HOOK_WARNING = (
    "UltraCode-Goal: UCG's guard is off on native Windows, where UCG 9.0.0 does not run yet, "
    "so this tool call goes ahead unchecked. Ways out: install the last 8.x release "
    "(`npx bmad-module-ultracode-goal@8 install`), remove UCG's hook entries from "
    "`.claude/settings.local.json`, or work in WSL."
)
# --- native_windows copy end ---

# On native Windows, where UCG 9.0.0 does not run, every tool call goes ahead
# with the warning, whatever armed this hook, before anything else is imported
# or read.
if sys.platform in NATIVE_WINDOWS_PLATFORMS:
    print(json.dumps({"systemMessage": HOOK_WARNING}))
    sys.exit(0)

# This hook imports nothing from lib/, so it keeps its own copy of
# lib/start_check.py's tested range and its encoding check between the two
# fence lines below, line for line, and the parity test in
# tests/test_kernel_self_check.py compares the two.
# --- start_check copy begin: lib/start_check.py, line for line ---
# The tested range: its lowest minor, and the first minor not tested.
LOWEST = (3, 11)
FIRST_UNTESTED = (3, 16)
RANGE = f">={LOWEST[0]}.{LOWEST[1]},<{FIRST_UNTESTED[0]}.{FIRST_UNTESTED[1]}"
# The newest minor inside the range, and the command that installs it.
INSIDE = f"{FIRST_UNTESTED[0]}.{FIRST_UNTESTED[1] - 1}"
INSTALL = f"uv python install {INSIDE}"


# UCG reads and writes its paths in UTF-8. Below Python 3.15, a start under -I takes the filesystem encoding from the
# locale's codec, which may be another (GB18030, Big5, EUC-JP, Latin-9); Python 3.15 runs in UTF-8 mode by default.
def encoding_problem(fix=None):
    """The cause and the fix, in one clause, where this Python's filesystem encoding is not UTF-8; None where it is.
    Python gives the encoding's normalized name (`utf-8`, `gb18030`, `big5hkscs`, `euc_jp`, `iso8859-15`). The fix is
    starting Claude Code again under a UTF-8 locale, or `fix` where one is given."""
    name = sys.getfilesystemencoding()
    if name.lower().replace("_", "-") in ("utf-8", "utf8"):
        return None
    if fix is None:
        fix = (
            "start Claude Code again under a UTF-8 locale, typed in a terminal outside the session (`LC_ALL=C.UTF-8 "
            "claude`, or a `.UTF-8` locale of your language)"
        )
    return (
        f"Python {sys.version_info[0]}.{sys.version_info[1]} runs with the filesystem encoding {name}, the locale's "
        f"codec, not UTF-8, so it cannot read the paths UCG records in UTF-8 as they are; {fix}"
    )


# --- start_check copy end ---

# On a Python below the tested range, which cannot evaluate this file's
# annotations, the guard refuses every tool call, exit 2, before anything else
# is read, as every kernel script refuses to start there, and says why: a
# traceback, exit 1, which the armed item's `onFailure` block turns into a
# refusal, would name no cause. That holds from Python 3.8: below that the file,
# which holds an assignment expression, cannot compile, and that block refuses
# every call with Python's own error.
if tuple(sys.version_info[:2]) < LOWEST:
    import os
    import re
    import shlex

    # The skill root as `shlex.quote` writes it, an empty quote pair between a character past ASCII and an ASCII
    # digit right after it, as _spelled below writes every command the guard prints.
    BELOW_RANGE = (
        "UltraCode-Goal guard: refusing this tool call, because the guard runs on Python "
        + "%d.%d.%d" % tuple(sys.version_info[:3])
        + f", outside the tested range {RANGE}, below it, where it cannot check a call. Arm UCG's hooks on a "
        + "Python inside the range: on a repository a segment launch armed, `uv run --no-config "
        + re.sub(
            "([^\\x00-\\x7f])(?=[0-9])",
            "\\1''",
            shlex.quote(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
        )
        + "/scripts/rearm.py`, typed in a terminal outside the session, arms them again on one; where none is "
        + f"installed, `{INSTALL}`, typed in a terminal, installs Python {INSIDE}."
    )
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": BELOW_RANGE,
                }
            }
        )
    )
    print(BELOW_RANGE, file=sys.stderr)
    sys.exit(2)

import bisect
import codecs
import contextlib
import errno
import fcntl
import fnmatch
import functools
import hashlib
import io
import os
import pwd
import re
import shlex
import stat
import subprocess
import time
import unicodedata
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple, NoReturn

DEFAULT_PROTECTED = ["main", "master"]
DEFAULT_EPIC_BRANCH_PREFIX = "ultracode/epic-"

# --- vocabulary copy begin: lib/vocab.py, value for value ---------------------
# This hook imports nothing from lib/ (module docstring), so it keeps its own
# copy of every table of lib/vocab.py, the kernel's one vocabulary, between
# this line and the end line below. The parity test in test_vocab.py reads the
# text between the two lines and compares each table with the module's, value
# for value, so a change to either side reds until it is made to both.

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

# --- vocabulary copy end ------------------------------------------------------

# This hook imports nothing from lib/ (module docstring), so it keeps its own
# copy of lib/git_call.py, the one entry point of every kernel git call, between
# the two fence lines below: the text between them is the module's own, line
# for line, and the parity test in test_git_call.py compares the two. The git
# the copy starts is chosen below it: `git_path`, the name the fenced git_call
# calls, is bound again after the start-time self-check, as lib/git_call.py
# binds it below its own fence, to the git the armed repository's segment
# record holds, the fenced PATH resolution being its fallback.
# --- git_call copy begin: lib/git_call.py, line for line --------------------
# The options a read puts before its subcommand: no repository hook (a hooks
# folder that holds none), no file-system monitor and no commit-graph file.
_GIT_CALL_READ_OPTIONS = ("-c", "core.hooksPath=" + os.devnull, "-c", "core.fsmonitor=false", "-c", "core.commitGraph=false")
# The variables a read adds: no optional lock, so no index write of its own,
# no replace ref and no grafts file, by a path no file can have: for a file
# that is there, an empty one too, git prints a hint on every call.
_GIT_CALL_READ_VARIABLES = {
    "GIT_OPTIONAL_LOCKS": "0",
    "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_GRAFT_FILE": os.devnull + "/none",
}
# The subcommands that print a patch, and those that check a signature.
_GIT_CALL_PATCH_COMMANDS = frozenset({"diff", "log", "show"})
_GIT_CALL_SIGNATURE_COMMANDS = frozenset({"log", "show"})
# The options before the subcommand that take the next word as their value.
_GIT_CALL_VALUE_OPTIONS = frozenset({"-c", "-C"})
# The resolved path, once there is one.
_git_call_resolved: list[str] = []


def git_path() -> str:
    """The absolute path of the git PATH gives, resolved once per process.

    A call starts it on a repository with no pin copy 1.

    Only an absolute folder of PATH counts, other than the current folder.
    Raises FileNotFoundError when none holds an executable git.
    """
    if not _git_call_resolved:
        here = os.path.realpath(os.getcwd())
        for folder in os.environ.get("PATH", "").split(os.pathsep):
            if not os.path.isabs(folder) or os.path.realpath(folder) == here:
                continue
            candidate = os.path.join(folder, "git")
            if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
                _git_call_resolved.append(candidate)
                break
        else:
            raise FileNotFoundError("no git in an absolute folder of PATH other than the current folder")
    return _git_call_resolved[0]


def git_call(
    args: list[str],
    cwd: str | os.PathLike | None,
    write: bool,
    *,
    input: bytes | str | None = None,
    timeout: float | None = None,
    text: bool | None = None,
    encoding: str | None = None,
    errors: str | None = None,
) -> subprocess.CompletedProcess:
    """Run git with `args` (its first word `git`) in `cwd`: a read unless `write`."""
    if not args or args[0] != "git":
        raise ValueError(f"git_call takes an argv whose first word is git, not {list(args)[:1]!r}")
    words = list(args[1:])
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env["GIT_TERMINAL_PROMPT"] = "0"
    if not write:
        index = 0
        while index < len(words) and words[index].startswith("-"):
            index += 2 if words[index] in _GIT_CALL_VALUE_OPTIONS else 1
        command = words[index] if index < len(words) else ""
        flags = []
        if command in _GIT_CALL_PATCH_COMMANDS:
            flags += ["--no-ext-diff", "--no-textconv"]
        if command in _GIT_CALL_SIGNATURE_COMMANDS:
            flags.append("--no-show-signature")
        words = [*words[:index], *_GIT_CALL_READ_OPTIONS, *words[index : index + 1], *flags, *words[index + 1 :]]
        env.update(_GIT_CALL_READ_VARIABLES)
    feed = {"input": input} if input is not None else {"stdin": subprocess.DEVNULL}
    return subprocess.run(
        [git_path(), *words],
        cwd=cwd,
        env=env,
        capture_output=True,
        timeout=timeout,
        text=text,
        encoding=encoding,
        errors=errors,
        **feed,
    )
# --- git_call copy end ---


# This hook imports nothing from lib/ (module docstring), so it keeps its own
# copy of the record resolver, lib/ucg_records.py, between the two fence
# lines below: the parts of it the start-time self-check, the handoff slots, the
# folders of a run (workflow_values), the attended steps and the run rules
# (run_of, run_rules_apply) need, each line the
# module's own, in the module's order, its reader of `.git` left out, since the
# hook is handed its common dir. The log_entries they call is the one fenced
# further below. What the attended steps read beyond it stands in their section.
# --- ucg_records copy begin: lib/ucg_records.py, line for line ---
STATE_ROOT_VARIABLE = "ULTRACODE_STATE_ROOT"

STATE_ROOT = "state-root"
COMMON_DIR = "common-dir"

_BASE_NAME = ".ultracode-goal"
_REPOS = "repos"
_COPIES = "ucg"
_KEY_LENGTH = 16

# Every record kind served: the home it lies in and its path below that home.
# A part in braces is given by the caller.
RECORD_KINDS = MappingProxyType(
    {
        # The common dir's copies.
        "pin-copy-1": (COMMON_DIR, "pin.json"),
        "pin-history-copy": (COMMON_DIR, "pin-history.jsonl"),
        "old-pin-history-copy": (COMMON_DIR, "pin-history-{date}.jsonl"),
        "run-history": (COMMON_DIR, "run-history.jsonl"),
        # The pin.
        "pin-copy-2": (STATE_ROOT, "pin/pin.json"),
        "pin-history": (STATE_ROOT, "pin/history.jsonl"),
        "old-pin-history": (STATE_ROOT, "pin/history-{date}.jsonl"),
        # Runs, and the guard's handoff slots.
        "run-record": (STATE_ROOT, "runs/{run_id}.json"),
        "handoff-slot": (STATE_ROOT, "runs/handoff/{pid}-{start_time}-{command_hash}.json"),
        # Segments and the tip.
        "segment-record": (STATE_ROOT, "segments/{segment_id}/{name}.jsonl"),
        "tip-record": (STATE_ROOT, "tip/{segment_id}.jsonl"),
        "tip-rulings": (STATE_ROOT, "tip/rulings.jsonl"),
        "gate-worktrees": (STATE_ROOT, "tip/gate-worktrees.jsonl"),
        # Logs.
        "epic-close": (STATE_ROOT, "logs/epic-close.jsonl"),
        "step-log": (STATE_ROOT, "resolve/step-log.jsonl"),
        "guard-log": (STATE_ROOT, "logs/guard.jsonl"),
        "queue": (STATE_ROOT, "queue/items.jsonl"),
        "metrics": (STATE_ROOT, "metrics/rows.jsonl"),
        # The privacy check.
        "folder-register": (STATE_ROOT, "privacy/folders.jsonl"),
        "key-source-cache": (STATE_ROOT, "privacy/key-sources.jsonl"),
        "privacy-terms": (STATE_ROOT, "privacy-terms.txt"),
    }
)

_PART = re.compile(r"\{(\w+)\}")
_PART_VALUE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:+-]{0,199}")
_FIXED = frozenset((home, template) for home, template in RECORD_KINDS.values() if "{" not in template)


class StateRootError(Exception):
    """A state root's base that cannot be placed: the message names why and the way out."""


def repo_key(common_dir: str | os.PathLike) -> str:
    """The state-root key of a repository, from its git common dir."""
    text = os.path.normcase(os.path.realpath(common_dir))
    return hashlib.sha256(os.fsencode(text)).hexdigest()[:_KEY_LENGTH]


# ---------------------------------------------------------------------------
# The two homes
# ---------------------------------------------------------------------------


def account_home() -> Path:
    """The home folder of the OS account record (never HOME)."""
    uid = os.getuid()
    try:
        return Path(pwd.getpwuid(uid).pw_dir)
    except KeyError:
        raise StateRootError(
            f"the account database holds no record for user id {uid}, so UCG has no home folder to keep "
            "its state root under: run UCG as a user the account database holds"
        ) from None


def state_root_base() -> Path:
    """ULTRACODE_STATE_ROOT while it is set, else `.ultracode-goal` under the account home."""
    moved = os.environ.get(STATE_ROOT_VARIABLE)
    if moved:
        if not os.path.isabs(moved):
            raise StateRootError(
                f"{STATE_ROOT_VARIABLE} is {moved!r}, not an absolute path: a relative path or one starting "
                "with ~ is read against each process's working folder, so a main checkout and its linked "
                f"worktrees would get two state roots. Set {STATE_ROOT_VARIABLE} to an absolute path, or unset it"
            )
        return Path(os.path.normpath(moved))
    return account_home() / _BASE_NAME


def _open_at_once(path: str, flags: int) -> int:
    return os.open(path, flags | os.O_NONBLOCK)


def read_regular(path: str | os.PathLike) -> bytes:
    """The bytes of the regular file at `path`, its type checked on the file once open: opened with O_NONBLOCK, a pipe
    there never holds the caller, and neither it nor a device is read. Raises the OSError of the open or of the read, a
    folder's among them, and one of its own where anything else stands there."""
    with open(path, "rb", opener=_open_at_once) as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise OSError(errno.EINVAL, "it is no regular file", str(path))
        return handle.read()


def same_common_dir(first: str | os.PathLike, second: str | os.PathLike) -> bool:
    """Whether two paths name one git common dir, read as the key reads them."""
    return os.path.normcase(os.path.realpath(first)) == os.path.normcase(os.path.realpath(second))


def can_be_a_path(name: str) -> bool:
    """Whether `name` can be the path of a file: it holds no NUL, and no character UTF-8 cannot write (a lone surrogate),
    which no record UCG writes holds."""
    return "\0" not in name and not any("\ud800" <= letter <= "\udfff" for letter in name)


def _pinned_location(common_dir: str | os.PathLike) -> tuple[Path, str] | None:
    """The state-root path and the common dir pin copy 1 records; None while it is absent or cannot be read, or where
    either can be no path."""
    path = common_dir_home(common_dir) / RECORD_KINDS["pin-copy-1"][1]
    try:
        record = json.loads(read_regular(path))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(record, dict):
        return None
    root, served = record.get("state_root"), record.get("common_dir")
    if not isinstance(root, str) or not os.path.isabs(root) or not isinstance(served, str):
        return None
    return (Path(root), served) if can_be_a_path(root) and can_be_a_path(served) else None


def state_root(common_dir: str | os.PathLike) -> Path:
    """The state root of the repository whose git common dir is `common_dir`: the one pin copy 1 names
    while it names that common dir, else `<base>/repos/<key>/`."""
    pinned = _pinned_location(common_dir)
    if pinned is None:
        return state_root_base() / _REPOS / repo_key(common_dir)
    root, served = pinned
    if same_common_dir(served, common_dir):
        return root
    # A moved or a copied repository folder: the base pin copy 1's state-root path lies under.
    return root.parent.parent / _REPOS / repo_key(common_dir)


def common_dir_home(common_dir: str | os.PathLike) -> Path:
    """The common dir's own folder for UCG's copies."""
    return Path(common_dir) / _COPIES


def record_path(kind: str, common_dir: str | os.PathLike, **parts: object) -> Path:
    """The path of a record of `kind`, with the parts its path takes (others are ignored)."""
    try:
        home, template = RECORD_KINDS[kind]
    except KeyError:
        raise ValueError(f"no record kind {kind!r}") from None
    values = {}
    for name in _PART.findall(template):
        if name not in parts:
            raise ValueError(f"a {kind} path needs {name}")
        value = str(parts[name])
        if not _PART_VALUE.fullmatch(value):
            raise ValueError(f"{name} {value!r} is not a name a record path takes")
        values[name] = value
    relative = template.format(**values)
    if values and (home, relative) in _FIXED:
        raise ValueError(f"{relative} is another record's path")
    base = state_root(common_dir) if home == STATE_ROOT else common_dir_home(common_dir)
    return base / relative


# ---------------------------------------------------------------------------
# The process a run belongs to
# ---------------------------------------------------------------------------

_PROC = "/proc"
_PS = "/bin/ps"
# One `-o` per column: a BSD `ps` takes all that follows a column's `=` as its heading, commas included. The name
# comes last, since it can hold spaces, and `-ww` keeps it whole.
_PS_ARGUMENTS = ("-A", "-ww", "-o", "pid=", "-o", "ppid=", "-o", "stat=", "-o", "lstart=", "-o", "comm=")
_PS_VARIABLES = {"LC_ALL": "C", "TZ": "UTC0"}
_PS_TIMEOUT = 10  # seconds
_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
# The states of a process that ended and whose entry is still there.
_ENDED = ("Z", "X")


class ProcessTableError(Exception):
    """A reading of the process table that decides nothing: the message says what could not be read."""


class Process(NamedTuple):
    """A live process, as the process table shows it."""

    pid: int
    parent: int
    name: str
    start_time: int


def _process_name(name: str, program: str) -> str:
    """The name of the process `name` whose program file is `program`: `claude` where that file lies in
    `claude/versions/`, as an install keeps each version of Claude Code, since one started by that path is named by its
    version."""
    return "claude" if f"/{os.path.dirname(program)}".endswith("/claude/versions") else name


def _program_file(pid: int | str) -> str:
    """The program file `/proc` gives for the process `pid`; empty where it gives none, as for another account's."""
    try:
        return os.readlink(f"{_PROC}/{pid}/exe")
    except OSError:
        return ""


def _proc_entry(pid: int | str) -> Process | None:
    """The live process `/proc` shows under `pid`, from one read of its entry; None when it shows none."""
    path = f"{_PROC}/{pid}/stat"
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except (FileNotFoundError, ProcessLookupError):  # the second: reaped between the opening and the read
        return None
    except OSError as error:
        raise ProcessTableError(f"{path} cannot be read ({error})") from None
    # `<pid> (<name>) <state> <parent> ...`, and the name can hold spaces and parentheses.
    head, _, rest = data.rpartition(b")")
    number, _, name = head.partition(b"(")
    fields = os.fsdecode(rest).split()
    try:
        entry = Process(int(number), int(fields[1]), _process_name(os.fsdecode(name), _program_file(pid)), int(fields[19]))
    except (IndexError, ValueError):
        raise ProcessTableError(f"{path} reads {data[:200]!r}, which is no entry UCG knows") from None
    return None if fields[0] in _ENDED else entry


def _ps_entry(line: str) -> Process | None:
    """The live process a line of `ps` shows; None for one that ended."""
    fields = line.split(None, 8)
    if fields[2:3] and fields[2].startswith(_ENDED):
        return None
    try:
        pid, parent, _, _, month, day, clock, year, name = fields
        hour, minute, second = clock.split(":")
        numbers = [int(number) for number in (year, _MONTHS.index(month) + 1, day, hour, minute, second)]
        started = datetime(*numbers, tzinfo=timezone.utc)
        return Process(int(pid), int(parent), _process_name(os.path.basename(name), name), int(started.timestamp()))
    except ValueError:
        raise ProcessTableError(f"{_PS} printed {line!r}, which is no entry UCG knows") from None


def _process_reader() -> Callable[[int], Process | None]:
    """What gives the live process of a pid, or None, from the system's process table; refused when the table does
    not show the process that asks, since no pid missing from it could then be told from one that is gone."""
    if sys.platform == "linux":
        own = _proc_entry("self")
        if own is None or own.pid != os.getpid():
            raise ProcessTableError(f"{_PROC} does not show process {os.getpid()}, which reads it")
        return _proc_entry
    try:
        done = subprocess.run(
            [_PS, *_PS_ARGUMENTS], env=_PS_VARIABLES, stdin=subprocess.DEVNULL, capture_output=True, timeout=_PS_TIMEOUT
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ProcessTableError(f"{_PS} gave no process table ({error})") from None
    if done.returncode != 0:
        raise ProcessTableError(f"{_PS} gave no process table (exit {done.returncode})")
    lines = {line.split(None, 1)[0]: line for line in os.fsdecode(done.stdout).split("\n") if line.strip()}
    if str(os.getpid()) not in lines:
        raise ProcessTableError(f"{_PS} does not show process {os.getpid()}, which reads it")
    return lambda pid: _ps_entry(lines[str(pid)]) if str(pid) in lines else None


def process_entry(pid: int) -> Process | None:
    """The live process of `pid`, from one reading of the process table; None when no live process has that pid.

    Raises ProcessTableError when the reading decides nothing, or `pid` is no process id.
    """
    if type(pid) is not int or pid < 1:
        raise ProcessTableError(f"{pid!r} is no process id")
    return _process_reader()(pid)


# ---------------------------------------------------------------------------
# The handoff slots
# ---------------------------------------------------------------------------


def command_hash(words: list[str]) -> str:
    """The hash of a kernel call: the sha256 of its words from the script path onward, as the shell splits them, in
    one JSON list whose characters past ASCII are escaped, so no word runs into the next."""
    return hashlib.sha256(json.dumps(words).encode("ascii")).hexdigest()


def fresh_handoff(path: Path, bound: int) -> dict | None:
    """The handoff slot at `path` while its time lies no more than `bound` seconds from now; None past that, and
    where no slot can be read there."""
    try:
        slot = json.loads(read_regular(path))
        age = datetime.now(timezone.utc) - datetime.fromisoformat(slot["written_at"])
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return None
    return slot if abs(age.total_seconds()) <= bound else None


# ---------------------------------------------------------------------------
# The run records
# ---------------------------------------------------------------------------

# The highest schema this release reads of a run record, of an entry of the run-history chain and of an Epic-close
# record.
_RUN_SCHEMA = 1
# The entries of the run-history chain that open a run and that end it.
RUN_LAUNCH_ENTRY = "run-launch"
RUN_END_ENTRY = "run-end"
# The fields of a run record its launch entry repeats: a record that differs from its entry in one of them is lost. Whose
# run it is, and what its stories' outcomes are read by: its Epic, its checkout and its gate profile.
LAUNCH_FIELDS = ("run_id", "segment", "epic", "session_id", "pid", "start_time", "checkout", "mode", "gate_profile", "written_at")
# The kind of each value the rules below read of a run record, its run id and its time apart.
_RUN_RECORD_KINDS = {"schema": int, "epic": str, "session_id": str, "pid": int, "start_time": int}


def _written_at(record: dict) -> datetime | None:
    """The time `record` was written at; None where it holds none that reads, one that names no zone included."""
    try:
        moment = datetime.fromisoformat(record["written_at"])
    except (KeyError, TypeError, ValueError):
        return None
    return moment if moment.tzinfo is not None else None


def read_run_record(common_dir: str | os.PathLike, run_id: str) -> dict | None:
    """The record of the run `run_id`; None where it is missing, cannot be read or is malformed: no JSON object of a
    schema this release reads, another run's record, or one that lacks what says whose run it is."""
    try:
        record = json.loads(read_regular(record_path("run-record", common_dir, run_id=run_id)).decode("utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(record, dict) or record.get("run_id") != run_id or _written_at(record) is None:
        return None
    if any(type(record.get(name)) is not kind for name, kind in _RUN_RECORD_KINDS.items()):
        return None
    return record if 1 <= record["schema"] <= _RUN_SCHEMA and record["session_id"] else None


def launched_record(common_dir: str | os.PathLike, entry: dict) -> dict | None:
    """The record of the run the launch entry `entry` opened; None where it is lost: it does not read
    (read_run_record), or it differs from the entry in a field the entry repeats, its Epic, its checkout and its gate
    profile among them. One that both hold alike, or both lack, does not differ."""
    record = read_run_record(common_dir, entry.get("run_id"))
    if record is None or any(record.get(name) != entry.get(name) for name in LAUNCH_FIELDS):
        return None
    return record


# ---------------------------------------------------------------------------
# The folders of a run
# ---------------------------------------------------------------------------

# The key an entry of a segment record holds run values under, and those of them that name a folder of the project.
WORKFLOW_VALUES = "workflow_values"
FOLDER_VALUES = ("implementation_artifacts", "test_artifacts", "trace_output_dir")
# The keys an entry that arms UCG's hooks names the project root it armed them in under, by its real path, and the place
# of that project below the top of its checkout, `.` at the top.
ARMED_CHECKOUT_KEY = "armed_checkout"
ARMED_PLACE_KEY = "armed_place"
# What a run value names the project root of the run by.
_PROJECT_ROOT_TOKEN = "{project-root}"


def _real_path(path: object) -> Path | None:
    """The real path of `path`, there or not; None where it is no absolute path as text, or one no path can hold."""
    try:
        return Path(os.path.realpath(path)) if isinstance(path, str) and os.path.isabs(path) else None
    except ValueError:
        return None


def checkout_top(armed: str, place: object) -> Path:
    """The top of the checkout that holds the project root `armed`, one an entry of a segment record armed, whose `place`
    below that top the entry holds: `armed` without it, which is told of a checkout that is gone too. A place counts where
    it is a relative path with no `..` whose parts are the last ones of `armed`. Without one, the top is the first folder at
    or above `armed` that holds a `.git`, while `armed` is a folder; else `armed` itself."""
    folder = Path(armed)
    below = Path(place).parts if isinstance(place, str) and place and not os.path.isabs(place) else None
    if below is not None and ".." not in below and folder.parts[len(folder.parts) - len(below) :] == below:
        return Path(*folder.parts[: len(folder.parts) - len(below)])
    above = (folder, *folder.parents) if os.path.isdir(folder) else ()
    return next((candidate for candidate in above if os.path.lexists(candidate / ".git")), folder)


def _parts_below(folder: str, top: Path | None) -> tuple[str, ...] | None:
    """The parts of the absolute path `folder` below the folder whose real path is `top`, as they are written, a link among
    them included; None where none of the folders the path goes through is that one, or `top` is None."""
    parts = Path(folder).parts
    # What stands before a `..` is no folder above the one the path names.
    first = max((index for index, part in enumerate(parts) if part == ".."), default=0) + 1
    return next((parts[end:] for end in range(first, len(parts) + 1) if _real_path(str(Path(*parts[:end]))) == top), None)


def _in_checkout(folder: object, top: Path | None, checkout: Path | None) -> object:
    """The recorded folder `folder` of a project whose checkout has its top at `top`, None for no checkout, at its place in the
    checkout `checkout`, or as it is where workflow_values says that it stays."""
    if checkout is None or top == checkout or _real_path(folder) is None or _PROJECT_ROOT_TOKEN in folder:
        return folder
    below = _parts_below(folder, top)
    if below is None or (top in checkout.parents and _parts_below(folder, checkout) is not None):
        return folder
    return str(checkout.joinpath(*below))


def workflow_values(entries: list[dict], checkout: object) -> dict:
    """The run values the entries `entries` of a segment record hold, as a run launched in `checkout` reads them: for each
    key of a `workflow_values` object, the value the latest entry whose object holds it gives, each folder of FOLDER_VALUES
    at its place in `checkout`.

    Each of those is told on its own, from the checkout that was armed when it was recorded: the one the latest entry at or
    before the value's own arms, that entry included. Its path below the top of that checkout (checkout_top) is kept as it
    is written, and a folder given through a link that leads to the checkout lies in it too. The folders are told by their
    paths alone, there or not.

    Two limits follow from that. A folder recorded in a third checkout that lies inside the armed one is moved by its
    path, as any other folder there. And a folder given through a link that lies outside the armed checkout and leads to a
    folder below its top stays as recorded, since no folder its path goes through is that top.

    A folder stays as recorded where `checkout` is no absolute path, as where a session belongs to no run; where no entry
    armed a checkout yet, or armed `checkout` itself; where it lies outside the armed checkout; where it is no absolute
    path or names `{project-root}`, which its reader resolves against the run's own project root; and where it lies in
    `checkout` already, a checkout inside the armed one."""
    here, top, values = _real_path(checkout), None, {}
    for entry in entries:
        if isinstance(entry.get(ARMED_CHECKOUT_KEY), str):
            top = _real_path(str(checkout_top(entry[ARMED_CHECKOUT_KEY], entry.get(ARMED_PLACE_KEY))))
        held = entry.get(WORKFLOW_VALUES)
        if isinstance(held, dict):
            values.update({key: _in_checkout(value, top, here) if key in FOLDER_VALUES else value for key, value in held.items()})
    return values


# ---------------------------------------------------------------------------
# Which session belongs to which run, and the run rules
# ---------------------------------------------------------------------------


def _run_log(kind: str, common_dir: str | os.PathLike) -> list[dict] | None:
    """Every entry of the log of `kind`, the run-history chain or the Epic-close log; none where it is missing, and
    None where it cannot be read or a newer release wrote one of its entries."""
    try:
        entries = log_entries(read_regular(record_path(kind, common_dir)), lambda entry: None, lambda text: None)
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return None
    return entries if all(entry["schema"] <= _RUN_SCHEMA for entry in entries) else None


def _names_session(run: dict, hook_input: dict, process: Process | None) -> bool:
    """Whether `run`, a run record or a launch entry, holds the session id of `hook_input`, or the process `process` by
    its pid and its start time."""
    if run.get("session_id") == hook_input.get("session_id"):
        return True
    return process is not None and (run.get("pid"), run.get("start_time")) == (process.pid, process.start_time)


def _run_ids(common_dir: str | os.PathLike) -> list[str]:
    """The run id each run record is kept under, in order; none where their folder is missing. Raises OSError where the
    folder cannot be listed, which `glob` hides on some of the Pythons UCG runs on."""
    try:
        names = os.listdir(record_path("run-record", common_dir, run_id="any").parent)
    except FileNotFoundError:
        return []
    return sorted(Path(name).stem for name in names if name.endswith(".json"))


def _launches(chain: list[dict]) -> list[dict]:
    """The launch entries of the run-history chain `chain`, the latest last."""
    return [entry for entry in chain if entry.get("entry") == RUN_LAUNCH_ENTRY]


def _runs_of(common_dir: str | os.PathLike, launches: list[dict], hook_input: dict, process: Process | None) -> list[dict]:
    """The record of each run that names the session, the latest launch last. Of the runs the launch entries `launches`
    opened, only the records whose entry names the session are read, since a record that differs from its entry is
    lost. A record with no launch entry, as where the chain was lost, is read too, and comes before them, by its time.
    Raises OSError where the records cannot be listed (_run_ids)."""
    launched = [entry.get("run_id") for entry in launches]
    unlisted = [read_run_record(common_dir, run_id) for run_id in _run_ids(common_dir) if run_id not in launched]
    records = sorted((record for record in unlisted if record is not None), key=_written_at)
    records += [launched_record(common_dir, entry) for entry in launches if _names_session(entry, hook_input, process)]
    return [record for record in records if record is not None and _names_session(record, hook_input, process)]


def _epic_closed(common_dir: str | os.PathLike, run: dict) -> bool:
    """Whether the Epic-close log holds a record of the Epic of `run` written after its launch. One written in the
    launch's own second is not known to come after it, and a log that cannot be read closes nothing."""
    launched = _written_at(run)
    closes = [close for close in _run_log("epic-close", common_dir) or [] if close.get("epic") == run["epic"]]
    return any(closed is not None and closed > launched for closed in map(_written_at, closes))


def run_of(common_dir: str | os.PathLike, hook_input: dict, process: Process | None) -> dict | None:
    """The record of the run the session of `hook_input` belongs to, on the repository whose git common dir is
    `common_dir`; None where it belongs to none.

    `hook_input` is a hook's input, or any mapping that holds the session's `session_id`, as a kernel script has it
    from its handoff slot. `process` is the session's `claude` process, the one CLAUDE_PID names for a hook and the one
    walk_to_claude ends at for a script; None where it cannot be told, and then the session id alone decides.

    A session belongs to a run when its session id is the one the run's record holds, or its process is the one the
    record holds. Of several such runs it is the latest launched, among those that hold its session id where one does.
    Where the record of that one is lost (launched_record) it is None, never an older run of the session, and where the
    records cannot be listed each of them counts as lost. Whether the run ended or its Epic was closed is not asked here.
    """
    launches = _launches(_run_log("run-history", common_dir) or [])
    try:
        runs = _runs_of(common_dir, launches, hook_input, process)
    except OSError:
        return None
    for told in (None, process):
        launched = [entry for entry in launches if _names_session(entry, hook_input, told)]
        if launched:
            return launched_record(common_dir, launched[-1])
        unlisted = [run for run in runs if _names_session(run, hook_input, told)]
        if unlisted:
            return unlisted[-1]
    return None


def run_rules_apply(common_dir: str | os.PathLike, hook_input: dict, process: Process | None) -> bool:
    """Whether the run rules apply to the session of `hook_input`, whose `claude` process is `process`, on the
    repository whose git common dir is `common_dir`, each given as run_of takes it.

    They apply while a run the session belongs to has no Epic-close record of its Epic after its launch: the end of the
    run alone lifts nothing. They apply to every session while the run-history chain cannot be read, or holds a launch
    with no run-end entry whose run record is lost, and while the run records cannot be listed. And where the session
    gives no session id or no process, so that it may be the one a record names, they apply to it as to that one while
    the run has no run-end entry. Every other session keeps the behaviour it has outside a run.
    """
    chain = _run_log("run-history", common_dir)
    if chain is None:
        return True
    ended = [entry.get("run_id") for entry in chain if entry.get("entry") == RUN_END_ENTRY]
    launches = _launches(chain)
    still_open = [launched_record(common_dir, entry) for entry in launches if entry.get("run_id") not in ended]
    if None in still_open:
        return True
    try:
        runs = _runs_of(common_dir, launches, hook_input, process)
    except OSError:
        return True
    session_id = hook_input.get("session_id")
    if process is None or not isinstance(session_id, str) or not session_id:
        runs += still_open
    return any(not _epic_closed(common_dir, run) for run in runs)
# --- ucg_records copy end ---


# The same for the pin library's has_pin, lib/pin_common.py, by which the
# self-check tells a repository a segment launch pinned: the text between the
# two fence lines below is the module's own fenced block, line for line.
# --- has_pin copy begin: lib/pin_common.py, line for line ---
# The segment record's name in its segment's folder.
SEGMENT_RECORD = "segment"
# The key an entry of the run-history chain or of a segment record carries a pin digest under.
PIN_DIGEST_KEY = "pin_digest"
# The pin copy and the pin-history copy of each home: the common dir's, then the state root's.
_HAS_PIN_COMMON_DIR_FILES = ("pin-copy-1", "pin-history-copy")
_HAS_PIN_STATE_ROOT_FILES = ("pin-copy-2", "pin-history")
# A segment id that stands for any, to find the folder every segment's folder lies in.
_HAS_PIN_ANY_SEGMENT = "any"


def _has_pin_digest_entry(path) -> bool:
    """Whether the log at `path` holds an entry carrying a pin digest; one that cannot be read counts as one."""
    try:
        data = read_regular(path)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    for line in data.split(b"\n"):
        try:
            entry = json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(entry, dict) and entry.get(PIN_DIGEST_KEY):
            return True
    return False


def _has_pin_file(path) -> bool:
    """Whether a pin file stands at `path`; one in a folder that cannot be searched counts as one."""
    try:
        os.lstat(path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except OSError:
        return True
    return True


def has_pin(common_dir) -> bool:
    """Whether any witness of a pin exists for the repository whose git common dir is `common_dir`."""
    for kind in _HAS_PIN_COMMON_DIR_FILES:
        if _has_pin_file(record_path(kind, common_dir)):
            return True
    if _has_pin_digest_entry(record_path("run-history", common_dir)):
        return True
    for kind in _HAS_PIN_STATE_ROOT_FILES:
        if _has_pin_file(record_path(kind, common_dir)):
            return True
    segments = record_path("segment-record", common_dir, segment_id=_HAS_PIN_ANY_SEGMENT, name=SEGMENT_RECORD).parent.parent
    try:
        names = os.listdir(segments)
    except FileNotFoundError:
        return False
    except OSError:
        return True
    for name in names:
        try:
            record = record_path("segment-record", common_dir, segment_id=name, name=SEGMENT_RECORD)
        except ValueError:
            continue
        if _has_pin_digest_entry(record):
            return True
    return False


# The branches the guard protects on a pinned repository whose current segment's record names none.
RECORDED_PROTECTED_DEFAULT = ("main", "master")


def recorded_protected_branches(values: dict) -> list[str]:
    """The branches the guard protects on a pinned repository, by the workflow values `values` its current segment's
    record holds: each name of a `protected_branches` list that is text, stripped, a blank one left out; the default
    where that leaves none or the value is no list. A segment launch records the tips of these very branches."""
    branches = values.get("protected_branches")
    names = [b.strip() for b in branches if isinstance(b, str) and b.strip()] if isinstance(branches, list) else []
    return names or list(RECORDED_PROTECTED_DEFAULT)


# --- has_pin copy end ---


# --- pin_state copy begin: lib/pin_common.py, line for line ---
# The schema of the pin this release writes and reads.
PIN_SCHEMA = 1
# The key a segment-record entry carries the hashes of the pin-history entries it carries under.
CARRIED_KEY = "pin_history_hashes"
# The way out of a pin pair the pin library reads as broken, as each refusal on one names it.
BROKEN_PIN_WAY_OUT = (
    "a broken-state ruling in the step log, which the next segment launch consumes, opening a new segment and "
    "writing a new pin"
)


def step_log_line(kind: str) -> str:
    """A step-log entry of `kind` (`boundary-declaration`, `pin-break-ruling` or `broken-state-ruling`) as the operator
    appends it: one JSON line whose time, now, makes it one no launch has consumed yet."""
    return json.dumps({"schema": 1, "entry": kind, "written_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})


def operator_appends(kind: str, common_dir) -> str:
    """The words of a refusal whose way out is a step-log entry of `kind`: the operator appends it, in a terminal
    outside the session, since the guard refuses a session's write under the state root; the line, and the file."""
    return (
        f"the operator appends, in a terminal outside the session, the line {step_log_line(kind)} to the step log, "
        f"{record_path('step-log', common_dir)} (its folder made where it is absent)"
    )


def resolve_step(kind: str, common_dir, armed: bool, where: str = "") -> str:
    """The words of a refusal whose way out is a step-log entry of `kind`: the step of `/ucg-resolve` that writes it from
    the operator's answer, `where` naming the session it is answered in where that is another than this one. Only where
    no armed guard can write the handoff slot that step takes (`armed` false) does the line the operator appends
    follow."""
    named, _dash, last = kind.rpartition("-")
    step = f"the {named} {last} in `/ucg-resolve` writes that entry from the operator's answer"
    if armed:
        return f"{step}{where}"
    return f"{step}, but no armed guard of UCG's can write the handoff slot of that step here, so {operator_appends(kind, common_dir)}"


def file_bytes(path) -> bytes:
    """The bytes of the file at `path`, a regular one, as read_regular reads it and raising what it raises."""
    return read_regular(path)


def line_hash(line: bytes) -> str:
    """The hash of one pin-history line, its line break included."""
    return hashlib.sha256(line).hexdigest()


def histories_agree(first: bytes, second: bytes, carried) -> bool:
    """Whether two pin-history copies agree, each read by the log rule (log_lines), so a piece an append cut off
    part-way, and the cut-line entry that names it, are left out: the same lines, or one the other's lines plus one
    final line whose hash is among `carried`. A copy that does not read by that rule agrees with none."""
    try:
        shorter, longer = sorted((log_lines(first), log_lines(second)), key=len)
    except RecordError:
        return False
    if shorter == longer:
        return True
    return len(longer) == len(shorter) + 1 and longer[:-1] == shorter and line_hash(longer[-1]) in carried


def pin_held(data: bytes, common_dir) -> dict | None:
    """The pin the bytes `data` of a pin copy hold, when a reader takes it: a JSON object of a schema from 1 to
    PIN_SCHEMA, serving the common dir `common_dir`, with an absolute state root, each a path a file can have; None
    otherwise."""
    try:
        record = json.loads(data)
    except (ValueError, RecursionError):
        return None
    if not isinstance(record, dict):
        return None
    schema = record.get("schema")
    if isinstance(schema, bool) or not isinstance(schema, int) or not 1 <= schema <= PIN_SCHEMA:
        return None
    root, served = record.get("state_root"), record.get("common_dir")
    if not isinstance(root, str) or not os.path.isabs(root) or not isinstance(served, str):
        return None
    if not can_be_a_path(root) or not can_be_a_path(served):
        return None
    return record if same_common_dir(served, common_dir) else None


def pin_pair_sound(common_dir, carried) -> bool:
    """Whether the pin pair of the repository whose git common dir is `common_dir` reads sound: both pin copies
    readable and holding the same bytes, a pin a reader takes (pin_held), and both pin-history copies readable and
    agreeing (histories_agree) by the hashes `carried`, those the current segment's record carries. Anything else
    reads broken."""
    try:
        pins = [file_bytes(record_path(kind, common_dir)) for kind in ("pin-copy-1", "pin-copy-2")]
        histories = [file_bytes(record_path(kind, common_dir)) for kind in ("pin-history-copy", "pin-history")]
    except OSError:
        return False
    if pins[0] != pins[1] or pin_held(pins[0], common_dir) is None:
        return False
    return histories_agree(histories[0], histories[1], carried)


# --- pin_state copy end ---


# --- log_entries copy begin: lib/record_io.py, line for line ---
# The key every record carries its schema under, and the top-level key of an append's cut-line entry.
SCHEMA_KEY = "schema"
CUT_LINE_KEY = "cut_line"


class RecordError(ValueError):
    """A record that cannot be read or written as a record."""


def _schema_of(record: object) -> int:
    if not isinstance(record, dict):
        raise RecordError("a record is a JSON object")
    schema = record.get(SCHEMA_KEY)
    if isinstance(schema, bool) or not isinstance(schema, int) or schema < 1:
        raise RecordError("a record carries schema, an integer from 1")
    return schema


def _whole_entry(line: bytes) -> dict | None:
    """The entry `line` holds when it is a whole entry: ended by a line break, a JSON object carrying schema. A line
    nested past what Python's JSON reader reads (RecursionError) holds none, as one that does not parse."""
    if not line.endswith(b"\n"):
        return None
    try:
        entry = json.loads(line.decode("utf-8"))
        _schema_of(entry)
    except (ValueError, RecursionError):
        return None
    return entry


def _lines(data: bytes) -> tuple[list[int], list[dict | None]]:
    """Where each line of a log starts, and the entry each holds when it is a whole entry, else None."""
    starts, entries = [], []
    begin = 0
    while begin < len(data):
        stop = data.find(b"\n", begin) + 1 or len(data)
        starts.append(begin)
        entries.append(_whole_entry(data[begin:stop]))
        begin = stop
    return starts, entries


def _named_run(entry: dict, data: bytes, starts: list[int], index: int) -> int | None:
    """The line the run a cut-line entry names starts on, when it names exactly the bytes right before it."""
    try:
        named = entry[CUT_LINE_KEY]
        offset = named["offset"]
        run = data[offset : starts[index]]
        first = bisect.bisect_left(starts, offset, 0, index)
        # A key the entry carries beyond these three is one a later release added: it is not read.
        if starts[first] == offset and (named["length"], named["sha256"]) == (len(run), hashlib.sha256(run).hexdigest()):
            return first
    except (TypeError, KeyError):
        pass
    return None


def log_entries(data: bytes, check, note) -> list[dict]:
    """Every entry of a log holding `data`, in order, by the one rule each reader of a log keeps, the kernel's and
    the hooks': the bytes after the last whole entry left out, a run of lines a cut-line entry right after it names
    exactly skipped, no cut-line entry handed on. Any other line that is not a whole entry, and a cut-line entry
    naming other bytes than the run right before it, raise RecordError: the log cannot be read. `check` is called
    on each entry read, the latest first, and `note` with the words of each piece left out or skipped."""
    starts, entries = _lines(data)
    return [entries[index] for index in _kept(data, starts, entries, check, note)]


def log_lines(data: bytes) -> list[bytes]:
    """The lines of a log holding `data` that hold the entries log_entries hands on, in order, each as its bytes,
    its line break included; RecordError where log_entries raises it. Two copies of one log compare by these."""
    starts, entries = _lines(data)
    bounds = [*starts, len(data)]
    kept = _kept(data, starts, entries, lambda entry: None, lambda text: None)
    return [data[bounds[index] : bounds[index + 1]] for index in kept]


def _kept(data: bytes, starts: list[int], entries: list[dict | None], check, note) -> list[int]:
    """The indexes of the lines of a log holding `data` (lines `starts`, entries `entries`) whose entries
    log_entries hands on, in order, by its rule."""
    last = max((index for index, entry in enumerate(entries) if entry is not None), default=-1)
    end = starts[last + 1] if last + 1 < len(starts) else len(data)
    if end < len(data):
        note(
            f"left out the {len(data) - end} bytes after its last whole entry, from offset {end}: "
            "an append under way or cut off, which the next append names"
        )
    kept = []
    index = last
    while index >= 0:
        entry = entries[index]
        if entry is None:
            raise RecordError(f"line {index + 1} is not a whole entry, and no cut-line entry right after it names it")
        check(entry)
        if CUT_LINE_KEY not in entry:
            kept.append(index)
            index -= 1
            continue
        first = _named_run(entry, data, starts, index)
        if first is None:
            raise RecordError(f"the cut-line entry on line {index + 1} names other bytes than the run right before it")
        note(
            f"skipped the {starts[index] - starts[first]} bytes from offset {starts[first]}: "
            f"an append cut off there, named by the cut-line entry on line {index + 1}"
        )
        index = first - 1
    kept.reverse()
    return kept


# --- log_entries copy end ---


# The start-time self-check. Armed in the kernel start form, the hook is
# started as `<start path> -I -S -B <this file> <common dir>`, the common
# dir of the repository the segment launch armed it for being its one argument,
# the armed scalar, which it reads in place of the hook input's working folder.
# Started in 8.0.0's command form, with no argument, it keeps 8.0.0's
# behaviour and runs no self-check.
# The name of a segment's folder: the current segment is the latest of them that holds a readable record, as the
# pin library reads it (lib/pin_common.py, current_segment).
_START_CHECK_SEGMENT = re.compile(r"seg-\d{8}T\d{6}Z", re.ASCII)


def _segments_folder(common_dir: str) -> Path:
    """The folder every segment's folder lies in, on the repository whose git common dir is `common_dir`."""
    return record_path("segment-record", common_dir, segment_id="any", name="segment").parent.parent


@functools.lru_cache(maxsize=2)
def _current_reading(common_dir: str) -> tuple[Path, tuple[dict, ...]] | None:
    """The current segment's record on the repository whose git common dir is `common_dir`, and its entries: the
    record in the latest segment folder that holds one that reads, a regular file that opens and reads as a log by
    the rule the kernel's reader keeps (the fenced log_entries). A folder with no record, with one that cannot be
    read or with a line that is not a whole entry before its last whole entry, and a name no record path takes, are
    skipped, as the pin library skips them (current_segment): a launch writes its record before anything else lands
    in a new folder, so such a folder, which a cut launch can leave, is no segment's yet. None where no folder holds
    one."""
    try:
        names = sorted((name for name in os.listdir(_segments_folder(common_dir)) if _START_CHECK_SEGMENT.fullmatch(name)), reverse=True)
    except OSError:
        return None
    for name in names:
        try:
            record = record_path("segment-record", common_dir, segment_id=name, name="segment")
            return record, tuple(log_entries(read_regular(record), lambda entry: None, lambda text: None))
        except (OSError, ValueError):
            continue
    return None


def _current_record(common_dir: str) -> Path | None:
    """The current segment's record (_current_reading); None where no segment folder holds one that reads."""
    reading = _current_reading(common_dir)
    return None if reading is None else reading[0]


def _record_entries(common_dir: str) -> tuple[dict, ...]:
    """Each entry of the current segment's record, in order, on the repository whose git common dir is `common_dir`;
    none where no segment folder holds a record that reads. Read once per process."""
    reading = _current_reading(common_dir)
    return () if reading is None else reading[1]


def _recorded_value(common_dir: str, key: str) -> str | None:
    """The string the current segment's record holds under `key` in its latest entry that has one, on the repository
    whose git common dir is `common_dir`; None where no segment, no record or no such entry can be read."""
    value = None
    for entry in _record_entries(common_dir):
        if isinstance(entry.get(key), str):
            value = entry[key]
    return value


def _recorded_start_path(common_dir: str) -> str | None:
    """The start path the current segment's record holds in its latest entry that has one, on the repository whose
    git common dir is `common_dir`; None where no segment, no record or no such entry can be read."""
    return _recorded_value(common_dir, "start_path")


def _start_problems(start: str) -> list[str]:
    """Each comparison of the self-check that fails for this process, against the recorded start path `start`."""
    failed = []
    if not sys.flags.isolated:
        failed.append("it runs without -I (sys.flags.isolated is 0)")
    if not sys.flags.no_site:
        failed.append("it runs without -S (sys.flags.no_site is 0)")
    running, recorded = os.path.realpath(sys.executable), os.path.realpath(start)
    if running != recorded:
        failed.append(f"it runs on the interpreter {running}, and the recorded start path {start} leads to {recorded}")
    return failed


def _start_check() -> None:
    """Refuse the call when the guard, armed in the kernel start form on a repository that holds a pin witness and
    a recorded start path, does not run isolated with no site on the recorded interpreter."""
    if len(sys.argv) < 2:
        return
    common_dir = sys.argv[1]
    if not has_pin(common_dir):
        return
    start = _recorded_start_path(common_dir)
    if start is None:
        return
    failed = _start_problems(start)
    if not failed:
        return
    _deny(
        "UltraCode-Goal guard: refusing this tool call, because the guard was not started in the kernel start form "
        "the segment launch armed it in, isolated with no site on the recorded interpreter: "
        f"{'; '.join(failed)}. The way out is `{_rearm_command()}`, typed in a terminal outside the session, which "
        "arms UCG's hooks again."
    )


_REARM = "rearm.py"


def _rearm_command() -> str:
    """The command the operator types in a terminal outside the session to arm UCG's hooks again: `rearm.py` of
    this skill, under `uv run --no-config`, never in the kernel start form."""
    return f"uv run --no-config {_quoted(os.path.dirname(_scripts_dir()))}/scripts/{_REARM}"


# --- The armed scalar, and the git the guard's git calls start ------------------


def _armed_scalar() -> str | None:
    """The armed scalar: the git common dir the hook command gives as the guard's one argument. None when the guard
    runs in 8.0.0's command form (no argument), or is loaded as a module rather than started as the hook."""
    if __name__ != "__main__" or len(sys.argv) < 2:
        return None
    return sys.argv[1]


@functools.lru_cache(maxsize=1)
def _pinned_common_dir() -> str | None:
    """The armed scalar when it leads to a repository that holds a pin witness (the fenced has_pin), else None: with
    no scalar or with no witness, the guard keeps 8.0.0's rules and reads no segment record. A witness that cannot be
    read raises, as it does in the start-time self-check, and the call is refused (main)."""
    common_dir = _armed_scalar()
    if common_dir is None:
        return None
    return common_dir if has_pin(common_dir) else None


@functools.lru_cache(maxsize=1)
def _kernel_start() -> str | None:
    """The recorded start path while the kernel start form is in force (the guard armed with a scalar that leads to
    a repository holding a pin witness): the one its current segment record holds. None elsewhere, where the guard
    keeps 8.0.0's rules (no kernel-form rule, the store exemption and its deny text as 8.0.0 has them), and None on
    a pinned repository where no segment folder holds a readable record with a start path, where the kernel-form
    rule fails closed (_kernel_start_gate)."""
    common_dir = _pinned_common_dir()
    if common_dir is None:
        return None
    return _recorded_start_path(common_dir)


def _own_start() -> str | None:
    """The start path the guard's own hook command names, its first word as the shell handed it to the interpreter
    (sys.orig_argv), when it is an absolute path: the path a session reads from that command before its first
    kernel call. None otherwise."""
    first = sys.orig_argv[0] if sys.orig_argv else ""
    return first if os.path.isabs(first) else None


# --- Where the guard takes its values ---------------------------------------------
# Armed in the kernel start form (_pinned_common_dir), the guard takes the protected
# branches, the implementation-artifacts folder, TEA's test-artifacts root and
# the Epic branch prefix from the segment record of the repository its armed
# scalar names, read through the fenced resolver copy: each from the latest
# entry of the current segment's record whose `workflow_values` object holds it,
# the object a segment launch writes from preflight's `--workflow-values`. The
# record holds the two folders of one checkout, the one armed when they were
# recorded, and a run of another, one in a linked worktree say, has its own:
# they are read at their place in the checkout of the run the calling session
# belongs to (the fenced workflow_values and run_of), whether that run has
# ended or not. A session of no run, or of one whose record is lost, has them
# as recorded. There the guard reads none of the four from its environment or
# from the hook input's working folder, so its hook command carries no
# environment. Elsewhere (8.0.0's command form, or a repository with no pin
# witness) each reader below reads 8.0.0's value from its environment, as 8.0.0
# does, and no run is looked for.

# The hook input this process decides on, once _decide has read it: whose run's folders the guard reads turns on it.
_judged_events: list[dict] = []
# The fenced reading of a log, which `_run_log` below calls once for each log.
_read_run_log = _run_log


@functools.lru_cache(maxsize=None)
def _run_log_once(kind: str, common_dir: str) -> list[dict] | None:
    return _read_run_log(kind, common_dir)


def _run_log(kind: str, common_dir: str | os.PathLike) -> list[dict] | None:  # noqa: F811  (binds the name the fenced functions call again)
    """The fenced _run_log, each log read once in a guard call, so that every rule of the call judges the same runs: the
    chain a launch or an end appends to meanwhile is the next call's. Loaded as a module, where no hook command armed it
    and one process asks for many repositories in turn, each call reads anew."""
    return _read_run_log(kind, common_dir) if _armed_scalar() is None else _run_log_once(kind, str(common_dir))


@functools.lru_cache(maxsize=1)
def _calling_run() -> dict | None:
    """The record of the run the calling session belongs to (the fenced run_of); None where it belongs to none, or to one
    whose record is lost. Raises where the hook input is not read yet: no value may be read before it is known whose it
    is, and the call is refused (main)."""
    if not _judged_events:
        raise RuntimeError("a value of the segment record was asked for before the hook input was read")
    return run_of(_pinned_common_dir(), _judged_events[-1], _session_process())


def _run_checkout() -> str | None:
    """The checkout of the calling session's run (_calling_run), as its record names it; None where it has none, or one
    that names none."""
    run = _calling_run()
    return None if run is None else run.get("checkout")


def _gone_checkout_note(impl: Path | None) -> str:
    """What a refusal that finds no current story in the implementation-artifacts folder `impl` says where that folder lies
    in the checkout of the calling session's run and that checkout is gone; empty anywhere else."""
    if impl is None or _pinned_common_dir() is None:
        return ""
    checkout = _run_checkout()
    if _real_path(checkout) is None or os.path.isdir(checkout) or _parts_below(str(impl), _real_path(checkout)) is None:
        return ""
    return (
        f" The checkout this session's run {_calling_run()['run_id']} was launched in, {checkout}, is gone, and its stories "
        "are read from the artifacts folder there: put that checkout back at its place, or launch a run from a checkout "
        "that is there."
    )


@functools.lru_cache(maxsize=1)
def _kernel_values() -> dict | None:
    """The values the guard reads while the kernel start form is in force: for each key of a `workflow_values` object
    in the armed repository's current segment record, the value the latest entry whose object holds it gives, its
    folders at their place in the checkout of the calling session's run; none where no segment folder holds a readable
    record. None elsewhere, where the guard reads 8.0.0's values from its environment: never on a pinned repository,
    whatever its segment folders hold."""
    if _pinned_common_dir() is None:
        return None
    return workflow_values(_record_entries(_pinned_common_dir()), _run_checkout())


def _recorded_folder(values: dict, key: str) -> Path | None:
    """The folder `values` holds under `key` when it is an absolute path; None for no value or one of another shape,
    so a relative path is never read against a working folder."""
    folder = values.get(key)
    return Path(folder) if isinstance(folder, str) and os.path.isabs(folder) else None


def _values_record() -> str:
    """The armed repository's current segment record, which a refusal or a note names where it holds no folder the
    guard needs; where no segment folder holds a readable record, the segments folder, saying so."""
    common_dir = _pinned_common_dir()
    record = _current_record(common_dir)
    if record is None:
        return f"(none: no folder under {_segments_folder(common_dir)} holds a readable one)"
    return str(record)


# The fenced PATH resolution, which `git_path` below falls back on.
_path_git_path = git_path


def _recorded_git() -> str | None:
    """The `git` path the armed repository's current segment record holds in its latest entry that has one, read
    through the armed scalar and the fenced resolver, when it can start: an absolute path to an executable file.
    None with no scalar, on a repository with no pin witness (no segment record is read then), where no entry holds
    one, and where the one it holds cannot start."""
    common_dir = _pinned_common_dir()
    if common_dir is None:
        return None
    recorded = _recorded_value(common_dir, "git")
    if recorded is None or not os.path.isabs(recorded) or not os.path.isfile(recorded) or not os.access(recorded, os.X_OK):
        return None
    return recorded


def git_path() -> str:  # noqa: F811  (binds the name the fenced git_call calls again)
    """The absolute path of the git a call starts: the one the armed repository's record holds, else PATH's. A git
    missing from both raises FileNotFoundError, as the fenced resolution does, and each call site's except clause
    takes it."""
    recorded = _recorded_git()
    return recorded if recorded is not None else _path_git_path()


# --- Bounded reads --------------------------------------------------------------
# The most bytes the guard reads of any file or text a worker names: the hook
# input on stdin, the story pointer, the tests-ran marker, the recorded
# baseline, the acceptance-test checklist and the staged content of a test file
# it lists. 4 MiB, 4,194,304 bytes: far above any such input a run writes, and
# a refusal past it ends the call with a decision well inside the hook's
# timeout. The run latch keeps its own, smaller cap (_LATCH_READ_CAP). The
# records the guard finds through its armed scalar (the pin witnesses, the
# segment record) are the kernel's, not named by a worker, and the fenced
# copies read them as the library does.
_READ_BOUND = 4 * 1024 * 1024


class _TooLarge(OSError):
    """A file a worker names holds more than _READ_BOUND bytes: it reads as one that cannot be read."""


def _bounded_bytes(path: str | os.PathLike) -> bytes:
    """The bytes of the file at `path`, opened without blocking (a FIFO with no writer reads as empty) and never more
    than _READ_BOUND + 1 of them read. Raises _TooLarge, an OSError, when it holds more than _READ_BOUND, and OSError
    or ValueError where it cannot be opened or read, as Path.read_bytes does."""
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    fd = os.open(path, flags)
    try:
        chunks: list[bytes] = []
        size = 0
        # Each read asks for what is left of _READ_BOUND + 1, so the loop ends at the end of the file or there.
        while chunk := os.read(fd, _READ_BOUND + 1 - size):
            chunks.append(chunk)
            size += len(chunk)
    finally:
        os.close(fd)
    if size > _READ_BOUND:
        raise _TooLarge(f"{path} holds more than {_READ_BOUND:,} bytes, the most the guard reads of a file a worker names")
    return b"".join(chunks)


class _Bounded:
    """A path whose `read_text` reads as Path.read_text does (the encoding's strict decoding, universal newlines),
    through _bounded_bytes."""

    def __init__(self, path: str | os.PathLike):
        self.path = path

    def read_text(self, encoding: str = "utf-8") -> str:
        return io.StringIO(_bounded_bytes(self.path).decode(encoding), newline=None).read()


def _run_in_utf8_mode() -> None:
    """Start the guard again in Python's UTF-8 mode where file names are not UTF-8.

    Below Python 3.15, on Linux and the other POSIX systems where Python spells
    file names in the locale's codec (never macOS, whose file names are UTF-8),
    a locale whose codec is not UTF-8 (such as GB18030, GBK, Big5 or EUC-JP)
    makes Python spell file names and the environment in that codec, while the
    event, read as UTF-8, spells them as Claude Code wrote them, and the paths
    UCG records in UTF-8 read as other text. Started again with `-X utf8` before
    stdin is read, the guard spells them all alike. The new start takes this
    process's arguments as the bytes it was given (/proc/self/cmdline), since
    Python's codec cannot always spell them back, and gives the new process the
    first of them as it came, so the start-time self-check and _own_start read
    what they read in a start under a UTF-8 locale. Where they cannot be read,
    or the start fails, the guard goes on in this mode, where _decide refuses
    every call, naming the codec (encoding_problem). Windows keeps file names
    and the environment as UTF-16.
    """
    if os.name != "posix" or sys.flags.utf8_mode:
        return
    if codecs.lookup(sys.getfilesystemencoding()).name == "utf-8":
        return
    try:
        with open("/proc/self/cmdline", "rb") as handle:
            argv = handle.read().split(b"\0")[:-1]
        if len(argv) < 2:
            return
        executable = argv[0] if b"/" in argv[0] else os.readlink(b"/proc/self/exe")
        os.execv(executable, [argv[0], b"-X", b"utf8", *argv[1:]])
    except OSError:
        return


def _refuse_input(cause: str) -> NoReturn:
    """Refuse the call, in one line, for hook input on stdin that cannot be read as Claude Code writes it."""
    _deny(
        f"UltraCode-Goal guard: refusing this tool call, because its hook input on stdin {cause}, so the call it "
        "describes cannot be read, and it is refused (failing closed) rather than let through unchecked."
    )


def _read_event() -> object:
    """The hook input on stdin, read as bytes up to _READ_BOUND and decoded as UTF-8, which Claude Code always
    writes, whatever the locale's codec (below Python 3.15, the stream's text would be the locale's). Input larger
    than that, input that is not UTF-8, empty input, and input that is not JSON are each refused (failing closed), in
    one line naming the cause: Claude Code sends every hook a JSON object."""
    stream = getattr(sys.stdin, "buffer", sys.stdin)
    raw = stream.read(_READ_BOUND + 1) if stream is not None else b""
    if len(raw) > _READ_BOUND:
        _deny(
            "UltraCode-Goal guard: refusing this tool call, because its hook input on stdin is larger than "
            f"{_READ_BOUND:,} bytes, the most the guard reads of a text a worker names, so the call it describes "
            "cannot be read whole, and it is refused (failing closed) rather than let through unchecked. Make it "
            "as smaller calls."
        )
    if isinstance(raw, bytes):
        try:
            raw = raw.decode("utf-8")
        except UnicodeDecodeError as error:
            _refuse_input(
                f"is not UTF-8, which Claude Code always writes (byte 0x{raw[error.start]:02x} at offset {error.start})"
            )
    if not raw.strip():
        _refuse_input("is empty, where Claude Code always sends a JSON object")
    try:
        return json.loads(raw)
    except json.JSONDecodeError as error:
        _refuse_input(f"is not JSON ({error.msg}, line {error.lineno} column {error.colno})")


def _allow() -> NoReturn:
    """No decision needed: stay silent, let the normal permission flow run. A kernel call that takes a handoff slot
    gets it here (_hand_off), once every gate let the call through, so a call the guard refuses leaves none."""
    if _handoff_calls:
        _hand_off(*_handoff_calls.pop())
    sys.exit(0)


def _deny(reason: str, hint: str = "") -> NoReturn:
    reason += hint
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    # Belt-and-suspenders: clients that ignore JSON still block on exit 2.
    print(reason, file=sys.stderr)
    sys.exit(2)


def _note(message: str) -> None:
    """Say something on stderr and RETURN (no decision, no exit).

    stdout is the decision channel: anything printed there is parsed as the
    hook's verdict, so a path that reaches no decision must stay off it.
    """
    print(message, file=sys.stderr)


def _protected_branches() -> list[str]:
    recorded = _kernel_values()
    if recorded is not None:
        # A list of names; any other shape, or a list naming none, names no branch, and the default holds. The fenced
        # copy's reading, which the segment launch records the tips of.
        return recorded_protected_branches(recorded)
    env = os.environ.get("ULTRACODE_PROTECTED_BRANCHES")
    if env:
        return [b.strip() for b in env.split(",") if b.strip()]
    return DEFAULT_PROTECTED


def _epic_branch_prefix() -> str:
    """The Epic branch prefix the protected-branch deny names: the recorded one in the kernel start form (the default
    where the record holds no text), else ULTRACODE_EPIC_BRANCH_PREFIX while it is set, as 8.0.0 reads it."""
    recorded = _kernel_values()
    if recorded is not None:
        prefix = recorded.get("epic_branch_prefix")
        return prefix if isinstance(prefix, str) else DEFAULT_EPIC_BRANCH_PREFIX
    return os.environ.get("ULTRACODE_EPIC_BRANCH_PREFIX", DEFAULT_EPIC_BRANCH_PREFIX)


def _current_branch(cwd: str | None) -> str | None:
    # Git prints a branch name as the bytes it stores it as, and the platform's
    # text decoding could not read every name (a byte that is not UTF-8, or on
    # Windows a UTF-8 name its ANSI code page lacks): the hook raised instead
    # of reporting the branch. The bytes are decoded as os.environ decodes
    # ULTRACODE_PROTECTED_BRANCHES (os.fsdecode: the locale's encoding with
    # surrogateescape on POSIX, UTF-8 on Windows). Read as UTF-8 whatever the
    # locale, a non-ASCII name under a locale that is not UTF-8 read one way
    # here and another in the list, and matched no protected name.
    try:
        out = git_call(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            cwd=cwd or None,
            write=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode == 0:
        branch = os.fsdecode(out.stdout).strip()
        return branch or None
    # An unborn HEAD (a fresh `git init`, nothing committed) fails rev-parse
    # while still printing the literal `HEAD`, which matched no protected name
    # and let a commit through on an unborn `main`. The symbolic ref still
    # names the branch; outside a repository it fails too, and None stands.
    try:
        ref = git_call(
            ["git", "symbolic-ref", "--short", "-q", "HEAD"],
            cwd=cwd or None,
            write=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if ref.returncode != 0:
        return None
    return os.fsdecode(ref.stdout).strip() or None


def _staged_index_nonempty(cwd: str | None) -> bool:
    """True only when something is provably staged for the next commit.

    `git diff --cached --quiet` implies `--exit-code`: 0 means nothing is
    staged, 1 means something is, and any other code (128 outside a repo, for
    one) means the probe could not answer. Unlike _current_branch above, which
    swallows the same failures and fails OPEN by returning None, this one fails
    CLOSED: an unanswerable probe reports "nothing staged" so the caller blocks
    the commit rather than waving through a commit it could not inspect.
    """
    try:
        out = git_call(
            ["git", "diff", "--cached", "--quiet"],
            cwd=cwd or None,
            write=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False  # git missing, timeout, ...: cannot answer -> fail closed
    if out.returncode == 0:
        return False  # nothing staged
    if out.returncode == 1:
        return True  # something staged
    return False  # any other exit code is a probe failure -> fail closed


def _intent_to_add_entries(cwd: str | None) -> list[str] | None:
    """The index's intent-to-add entries (`git add -N`), named from the top
    level, or None when git cannot say (the caller fails closed on None).

    Porcelain `git diff --cached` reads such an entry as absent from the
    index, which is why the empty-index probe above never counts one as
    staged work, and the same command with `--ita-visible-in-index` reads it
    as an empty file. An entry that is no mark reads the same in both, so
    the marks are the paths of the (status, path) pairs only one of them
    lists. Pairs, not names, and both directions: a mark over a path HEAD
    holds (`git rm --cached p`, then `git add -N p`, status `DA`) is listed
    as `M` with marks visible and `D` without, so a name-only subtraction
    dropped it; over a file HEAD holds empty (an `__init__.py`), the visible
    form lists nothing at all (the mark's empty blob is HEAD's) and only the
    other lists `D`. Either way the commit deletes HEAD's file.
    Both compare the index with HEAD (with the empty tree on an unborn HEAD),
    so a marked file since deleted or moved out of the work tree is still
    listed, where `git status` would show it as ` D` or pair it into a
    rename. `diff.relative=false` keeps both lists whole and named from the
    top level whatever folder the hook runs in. Its own probe on purpose:
    this hook imports nothing from its siblings.
    """
    listed: list[set[tuple[bytes, bytes]]] = []
    for visible in (["--ita-visible-in-index"], []):
        try:
            out = git_call(
                ["git", "-c", "diff.relative=false", "diff", "--cached", *visible,
                 "--name-status", "--no-renames", "-z"],
                cwd=cwd or None,
                write=False,
                timeout=10,
            )
        except (OSError, subprocess.SubprocessError):
            return None  # git missing, timeout, ...: cannot answer -> fail closed
        if out.returncode != 0:
            return None  # any non-zero exit is a probe failure -> fail closed
        # `-z` with `--no-renames`: a status field, then its path, each
        # NUL-terminated, so the fields pair up in order.
        fields = out.stdout.split(b"\0")[:-1]
        if len(fields) % 2:
            return None  # a status with no path: unreadable output -> fail closed
        listed.append(set(zip(fields[0::2], fields[1::2])))
    visible_pairs, plain_pairs = listed
    return sorted({os.fsdecode(path) for _, path in visible_pairs ^ plain_pairs})


def _impl_artifacts(cwd: str | None) -> Path | None:
    recorded = _kernel_values()
    if recorded is not None:
        return _recorded_folder(recorded, "implementation_artifacts")
    env = os.environ.get("ULTRACODE_IMPL_ARTIFACTS")
    if env:
        return Path(env)
    if cwd:
        return Path(cwd) / "_bmad-output" / "implementation-artifacts"
    return None


def _test_artifacts() -> Path | None:
    """TEA test-artifacts root: the recorded one in the kernel start form,
    else from env ONLY.

    Mirrors _impl_artifacts above but deliberately WITHOUT its cwd-derived
    fallback. Hooks armed by a run that predates the un-skip proof inject no
    ULTRACODE_TEST_ARTIFACTS; synthesizing a path here would pull every such
    session into scope and brick its commits on a checklist it never wrote.
    Unset means out of scope (an advisory note, never a deny); fail-closed
    behavior applies only *within* scope, once the var is set. In the kernel
    start form a segment record that holds no root is out of scope the same
    way.
    """
    recorded = _kernel_values()
    if recorded is not None:
        return _recorded_folder(recorded, "test_artifacts")
    env = os.environ.get("ULTRACODE_TEST_ARTIFACTS")
    if env:
        return Path(env)
    return None


def _current_story(impl: Path | None) -> str | None:
    # A blank ULTRACODE_STORY_ID counts as unset, as the Stop hook reads it, so
    # both hooks resolve the same story from the same .current-story marker.
    sid = (os.environ.get("ULTRACODE_STORY_ID") or "").strip()
    if sid:
        return sid
    if impl is not None:
        marker = impl / ".current-story"
        if marker.is_file():
            # A pointer that cannot be read or decoded names no story, so the
            # tests-ran gate denies: an exception here would end the hook with
            # no decision, and the commit would go through.
            try:
                return _Bounded(marker).read_text(encoding="utf-8").strip() or None
            except (OSError, UnicodeDecodeError):
                return None
    return None


# --- git write detection ----------------------------------------------------
# `git commit` and `git push` are the targets. A shell segment counts as a git
# write only when `git` is its LEADING token (once leading `VAR=val`
# assignments and known exec wrappers are stripped) and the subcommand it would
# run is exactly one of those verbs. Anchoring on the leading token is what
# keeps a verb merely MENTIONED (inside an `echo`, a log line, a here-string)
# from being read as a real commit; matching the verb by exact token equality is
# what keeps `git commit-tree`-style near-misses out, which a trailing `\b`
# never did (`-` is itself a word boundary). A subcommand that is not one git
# runs before any alias counts as both verbs (_unknown_subcommand_verbs).

_WRITE_VERBS = frozenset({"commit", "push"})

# Legacy matches-anywhere scan. Kept ONLY as the fail-closed fallback for a
# segment this tokenizer cannot honestly read (see _segment_write_verbs): for
# those, biasing toward a deny beats guessing.
_GIT_WRITE_ANYWHERE = re.compile(
    r"\bgit\b[^\n;&|]*?\b(?P<verb>commit|push)\b", re.IGNORECASE
)

# Commands that exec another command, so the real leading token sits further
# right. Extendable on purpose: add a name here and its prefixed form anchors
# too. A wrapper NOT on this list leaves a non-`git` leading token and its
# segment is allowed through: the accepted residual, stated in
# references/preflight.md rather than hidden.
_EXEC_WRAPPERS = frozenset(
    {
        "env",
        "command",
        "sudo",
        "time",
        "nice",
        "nohup",
        "timeout",
        "setsid",
        "stdbuf",
        "ionice",
        "doas",
        "exec",
        "builtin",
    }
)
# The most wrappers read ahead of a segment's head, by the git reading
# (_token_write_verbs) and by the rebinding scan (_segment_rebinds): a bound,
# not a behavior anyone should rely on. Past it each fails closed, so a long
# run of wrappers can neither overflow the stack nor cost time quadratic in
# its length.
_MAX_WRAPPERS = 32

# Shells whose `-c` string payload is re-entered as a command in its own right.
_SHELL_WRAPPERS = frozenset({"sh", "bash", "zsh", "dash"})

# Shell keywords and group openers that occupy the command position inside a
# compound command. Without these, `then git commit`, `do git commit` and
# `( git commit )` lead with a token that is neither `git` nor any wrapper, so
# the segment classified as "no git write" and skipped EVERY commit gate.
# Stripping them is biased toward finding the `git`, exactly as _EXEC_WRAPPERS
# is: a keyword consumed here can only ever make the guard see more, never less.
_SHELL_KEYWORDS = frozenset(
    {
        "if",
        "then",
        "elif",
        "else",
        "fi",
        "for",
        "while",
        "until",
        "do",
        "done",
        "case",
        "esac",
        "select",
        "function",
        "coproc",
        "!",
        "{",
        "}",
        "(",
        ")",
    }
)

# Group openers can also sit glued to the command name (`(git commit -m x)` is
# a valid subshell), where they are part of the first token rather than a token
# of their own.
_GROUP_OPENERS = "({"

# A redirection operator, with its descriptor, at the start of a word; what
# follows it in the same word is its target.
_REDIRECTION = re.compile(r"^\d*(?:&>>|&>|>>|>&|>\||<<<|<<-|<<|<>|<&|>|<)")

# Global `git` options taking a SEPARATE value. The value must be skipped along
# with the option, or `git -C <path> commit` would read <path> as the
# subcommand and wave a real commit through.
_GIT_VALUE_OPTIONS = frozenset(
    {
        "-C",
        "-c",
        "--git-dir",
        "--work-tree",
        "--namespace",
        "--exec-path",
        "--config-env",
        "--super-prefix",
        "--attr-source",
        "--shallow-file",
    }
)

_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

# Openers of a substitution that runs a command this tokenizer cannot see. A
# segment carrying one takes the fail-closed path instead of being anchored.
_SUBSTITUTION_MARKERS = ("$(", "`", "<(")

# Depth cap on `sh -c` recursion: a bound, not a behavior anyone should rely on.
# Past it, a `git` the guard cannot read deeper counts as both verbs.
_MAX_SHELL_DEPTH = 4
_GIT_WORD = re.compile(r"\bgit\b")

# A short-option cluster that carries `-c`, whose operand is the command string.
# Matching only the bare `-c` token was a fail-open: every real combined form
# (`bash -lc`, `sh -lc`, `bash -cx`, `zsh -ic`, `bash -ec`) located no payload,
# so the segment classified as carrying no git write and took the allow path
# BEFORE the protected-branch, tests-ran, marker-freshness and empty-index gates.
# The `c` is matched anywhere in the cluster, not just at the end, because the
# shells treat it positionally-indifferently: `bash -cx` and `bash -xc` both run
# the next token (verified against bash, sh and dash). A long option (`--login`)
# cannot match, since the character after the lone leading dash must be a letter.
_PAYLOAD_FLAG = re.compile(r"^-[A-Za-z]*c[A-Za-z]*$")


# --- git subcommands that are not git's own --------------------------------
# `git ci` runs `git commit` when `alias.ci = commit`, and nothing in the
# command says what an alias runs: git reads it from configuration the command
# can change before git starts. Whether `git <name>` is an external
# `git-<name>` command instead depends on PATH, which can differ between this
# hook and the shell that runs the command, or change inside it. So the guard
# reads neither. A git subcommand counts as no write only when it is one of
# git's built-in commands, which git runs before any alias and which nothing
# can move or shadow, spelled as git spells it (git matches its command names
# case-sensitively, so `git LOG` runs `alias.log`), or one of the commands git
# ships as scripts in its exec-path, while the command does not mention that
# path. Every other subcommand (an alias, an external command such as `git
# lfs`, a typo) counts as both verbs, so the commit and push gates judge it,
# and the deny names it (_unknown_hint). A built-in whose job is to run another
# git subcommand stays off the list (`for-each-repo`). Only commands built in on every
# supported build belong on the first list: none newer than Git 2.30, and no
# `whatchanged`, which Git 3.0 drops. A test checks both lists on both CI legs.
_GIT_COMMANDS = frozenset(
    {
        "add", "am", "annotate", "apply", "archive", "bisect", "blame",
        "branch", "bugreport", "bundle", "cat-file", "check-attr",
        "check-ignore", "check-mailmap", "check-ref-format", "checkout",
        "checkout-index", "cherry", "cherry-pick", "clean", "clone", "column",
        "commit-graph", "commit-tree", "config", "count-objects", "credential",
        "describe", "diff", "diff-files", "diff-index", "diff-tree",
        "difftool", "fast-export", "fast-import", "fetch", "fetch-pack",
        "fmt-merge-msg", "for-each-ref", "format-patch",
        "fsck", "gc", "grep", "hash-object", "help", "index-pack", "init",
        "init-db", "interpret-trailers", "log", "ls-files", "ls-remote",
        "ls-tree", "mailinfo", "mailsplit", "maintenance", "merge",
        "merge-base", "merge-file", "merge-index", "merge-tree", "mktag",
        "mktree", "multi-pack-index", "mv", "name-rev", "notes",
        "pack-objects", "pack-refs", "patch-id", "prune", "prune-packed",
        "pull", "range-diff", "read-tree", "rebase", "receive-pack", "reflog",
        "remote", "repack", "replace", "rerere", "reset", "restore",
        "rev-list", "rev-parse", "revert", "rm", "send-pack", "shortlog",
        "show", "show-branch", "show-index", "show-ref", "sparse-checkout",
        "stage", "stash", "status", "stripspace", "switch", "symbolic-ref",
        "tag", "unpack-objects", "update-index", "update-ref",
        "update-server-info", "upload-archive", "upload-pack", "var",
        "verify-commit", "verify-pack", "verify-tag", "version", "worktree",
        "write-tree",
    }
)
# Commands git ships as scripts in its exec-path, which it also runs before an
# alias of the name, unless the command moves that path (`--exec-path`,
# `GIT_EXEC_PATH`): a mention of it anywhere in the command, a nested shell's
# included, makes them count as both verbs too.
_GIT_SCRIPT_COMMANDS = frozenset({"filter-branch", "mergetool", "quiltimport", "request-pull", "submodule"})
_EXEC_PATH_TEXT = re.compile(r"exec[-_]path", re.IGNORECASE)

# What a git subcommand that is not git's own counts as: both verbs, so the
# commit and push gates judge it, which is where the doubt belongs.
_UNRESOLVED_VERBS = frozenset(_WRITE_VERBS)

# A subcommand the deny's hint may quote: the shape of a command or alias name,
# so a fragment torn from a quoted argument never reaches the reason.
_NAME_SHAPE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


class _CommandScope:
    """What classifying one command collects and reuses along the way."""

    def __init__(self, command: str = "") -> None:
        self.moves_exec_path = bool(_EXEC_PATH_TEXT.search(command))
        # The subcommands counted as both verbs, in the order first met.
        self.unknown: dict[str, None] = {}
        # Each substitution body's verbs at a depth, so the four readings of a
        # command, and their own readings of a nested body, classify it once
        # there (a body met at the depth cap is read more shallowly elsewhere).
        self.bodies: dict[tuple[str, int], set[str]] = {}


class _Lexer(shlex.shlex):
    """shlex.shlex with a token built in a list, so a long word lexes in
    linear time.

    The stdlib's read_token adds each character to the token with
    `self.token += nextchar`, and CPython copies the whole string for every
    such add to an attribute, so a word of n characters cost time in n
    squared: a Bash command holding one word of about 2.5 MB kept the guard
    past Claude Code's 600 s hook timeout, which under the guard item's
    `"onFailure": "block"` refuses the call. This read_token is the stdlib's
    (CPython 3.11 to 3.14 ship the same one; the header's range,
    `>=3.11,<3.16`, also allows 3.15, on which CI runs the tests), branch
    for branch, with the token kept as a list of characters and joined once
    at its end; only its debug prints are left out, since the guard never
    sets `debug`. Every other method is shlex's own, and the tests compare
    the two readings on generated text on every minor of that range.
    """

    def read_token(self):  # noqa: C901, PLR0912  (the stdlib's state machine, kept whole)
        quoted = False
        escapedstate = " "
        token: list[str] = []
        while True:
            if self.punctuation_chars and self._pushback_chars:
                nextchar = self._pushback_chars.pop()
            else:
                nextchar = self.instream.read(1)
            if nextchar == "\n":
                self.lineno += 1
            if self.state is None:
                token = []  # past end of file
                break
            elif self.state == " ":
                if not nextchar:
                    self.state = None  # end of file
                    break
                elif nextchar in self.whitespace:
                    if token or (self.posix and quoted):
                        break  # emit current token
                    else:
                        continue
                elif nextchar in self.commenters:
                    self.instream.readline()
                    self.lineno += 1
                elif self.posix and nextchar in self.escape:
                    escapedstate = "a"
                    self.state = nextchar
                elif nextchar in self.wordchars:
                    token = [nextchar]
                    self.state = "a"
                elif nextchar in self.punctuation_chars:
                    token = [nextchar]
                    self.state = "c"
                elif nextchar in self.quotes:
                    if not self.posix:
                        token = [nextchar]
                    self.state = nextchar
                elif self.whitespace_split:
                    token = [nextchar]
                    self.state = "a"
                else:
                    token = [nextchar]
                    if token or (self.posix and quoted):
                        break  # emit current token
                    else:
                        continue
            elif self.state in self.quotes:
                quoted = True
                if not nextchar:  # end of file
                    raise ValueError("No closing quotation")
                if nextchar == self.state:
                    if not self.posix:
                        token.append(nextchar)
                        self.state = " "
                        break
                    else:
                        self.state = "a"
                elif self.posix and nextchar in self.escape and self.state in self.escapedquotes:
                    escapedstate = self.state
                    self.state = nextchar
                else:
                    token.append(nextchar)
            elif self.state in self.escape:
                if not nextchar:  # end of file
                    raise ValueError("No escaped character")
                # In posix shells, only the quote itself or the escape
                # character may be escaped within quotes.
                if escapedstate in self.quotes and nextchar != self.state and nextchar != escapedstate:
                    token.append(self.state)
                token.append(nextchar)
                self.state = escapedstate
            elif self.state in ("a", "c"):
                if not nextchar:
                    self.state = None  # end of file
                    break
                elif nextchar in self.whitespace:
                    self.state = " "
                    if token or (self.posix and quoted):
                        break  # emit current token
                    else:
                        continue
                elif nextchar in self.commenters:
                    self.instream.readline()
                    self.lineno += 1
                    if self.posix:
                        self.state = " "
                        if token or (self.posix and quoted):
                            break  # emit current token
                        else:
                            continue
                elif self.state == "c":
                    if nextchar in self.punctuation_chars:
                        token.append(nextchar)
                    else:
                        if nextchar not in self.whitespace:
                            self._pushback_chars.append(nextchar)
                        self.state = " "
                        break
                elif self.posix and nextchar in self.quotes:
                    self.state = nextchar
                elif self.posix and nextchar in self.escape:
                    escapedstate = "a"
                    self.state = nextchar
                elif (
                    nextchar in self.wordchars
                    or nextchar in self.quotes
                    or (self.whitespace_split and nextchar not in self.punctuation_chars)
                ):
                    token.append(nextchar)
                else:
                    if self.punctuation_chars:
                        self._pushback_chars.append(nextchar)
                    else:
                        self.pushback.appendleft(nextchar)
                    self.state = " "
                    if token or (self.posix and quoted):
                        break  # emit current token
                    else:
                        continue
        result = "".join(token)
        self.token = ""
        if self.posix and not quoted and result == "":
            result = None
        return result


def _tokenize(segment: str) -> list[str]:
    """Split one shell segment into words; raises ValueError on bad quoting.

    A named seam on purpose: it gives the fail-closed fallback below a single
    trigger to catch, instead of scattering shlex handling through the caller.
    It is shlex.split's own reading (posix, split at whitespace, no comments),
    through _Lexer, so a long word costs time linear in its length.
    """
    lexer = _Lexer(segment, posix=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    return list(lexer)


def _git_subcommand_index(tokens: list[str]) -> int | None:
    """Where the subcommand `git` would run sits among the tokens after `git`."""
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token in _GIT_VALUE_OPTIONS:
            index += 2  # skip the option AND its separate value
            continue
        if token.startswith("-"):
            index += 1
            continue
        return index
    return None


def _unknown_subcommand_verbs(name: str, scope: _CommandScope | None) -> set[str]:
    """Both verbs for `git <name> ...` when `name` is not one of git's own commands.

    Empty for a built-in command (_GIT_COMMANDS) and, while the command does
    not mention git's exec-path, for one git ships as a script there
    (_GIT_SCRIPT_COMMANDS). Anything else counts as both verbs and is recorded
    on the scope, when it has a name's shape, for the deny's hint.
    """
    if name in _GIT_COMMANDS:
        return set()
    if name in _GIT_SCRIPT_COMMANDS and not (scope and scope.moves_exec_path):
        return set()
    if scope is not None and _NAME_SHAPE.match(name):
        scope.unknown.setdefault(name, None)
    return set(_UNRESOLVED_VERBS)


def _substitution_bodies(text: str) -> list[str]:
    """The commands inside each `$(...)`, `<(...)`, `>(...)` and backtick pair.

    Text in single quotes is skipped, since the shell substitutes nothing
    there (`echo 'run `git ci` later'`), and so is a backslash-escaped
    character; double quotes do not stop a substitution. Parentheses are
    counted, not parsed, and a heredoc is read as plain text: a body that comes
    out wrong is classified anyway, which can only add verbs.
    """
    bodies: list[str] = []
    index = 0
    in_double = False
    while index < len(text):
        char = text[index]
        if char == "\\":
            index += 2
        elif char == "'" and not in_double:
            end = text.find("'", index + 1)
            index = len(text) if end == -1 else end + 1
        elif char == '"':
            in_double = not in_double
            index += 1
        elif text.startswith(("$(", "<(", ">("), index):
            start = index = index + 2
            level = 1
            while index < len(text) and level:
                if text[index] == "(":
                    level += 1
                elif text[index] == ")":
                    level -= 1
                index += 1
            bodies.append(text[start : index - 1 if level == 0 else index])
        elif char == "`":
            end = text.find("`", index + 1)
            end = len(text) if end == -1 else end
            bodies.append(text[index + 1 : end])
            index = end + 1
        else:
            index += 1
    return bodies


# shlex's punctuation mode yields a run of these characters as one token (a
# newline is one of them, so it ends a segment as it does in bash). The run is
# split into bash's own operators, longest first: a control operator ends a
# segment (`;`, `&&`, `|&`, a newline, the `()` of a function definition, a
# process substitution's `<(` or `>(`, so `true;>(git commit)` reads its
# body), and a redirection (`>&`, `>|`, `<<`) stays in the segment it opens,
# where _strip_leading_noise reads it.
_PUNCTUATION = "();<>|&\n"
_OPERATORS = (
    ";;&", "&>>", "<<<", "<<-", ";;", ";&", "&&", "||", "|&", "&>", ">>", ">&",
    "<&", ">|", "<>", "<<", "<(", ">(", ";", "&", "|", "<", ">", "(", ")", "\n",
)  # fmt: skip
_CONTROL_OPERATORS = frozenset(
    {";;&", ";;", ";&", "&&", "||", "|&", ";", "&", "|", "(", ")", "\n", "<(", ">("}
)


# Punctuation inside quotes, or escaped, is a word's text, not an operator, but
# shlex hands a quoted `')>'` back as `)>`, which reads as one. So it is masked
# before lexing, with a quote scan that follows shlex's own posix rules (a
# backslash escapes outside single quotes; single quotes take everything up to
# the next one; double quotes take an escaped character as it is), and unmasked
# in the tokens after.
_MASK_BASE = 0xE000


def _mask_quoted(text: str) -> str:
    """`text` with each punctuation character inside quotes or escaped masked.

    Unbalanced quotes leave the text as it is, for shlex to refuse.
    """
    out: list[str] = []
    index = 0
    size = len(text)

    def masked(char: str) -> str:
        return chr(_MASK_BASE + ord(char)) if char in _PUNCTUATION else char

    while index < size:
        char = text[index]
        if char == "\\" and index + 1 < size:
            out.append(char + masked(text[index + 1]))
            index += 2
        elif char == "'":
            end = text.find("'", index + 1)
            if end == -1:
                return text
            out.append("'" + "".join(masked(c) for c in text[index + 1 : end]) + "'")
            index = end + 1
        elif char == '"':
            end = index + 1
            body: list[str] = []
            while end < size and text[end] != '"':
                if text[end] == "\\" and end + 1 < size:
                    body.append(text[end] + masked(text[end + 1]))
                    end += 2
                else:
                    body.append(masked(text[end]))
                    end += 1
            if end >= size:
                return text
            out.append('"' + "".join(body) + '"')
            index = end + 1
        else:
            out.append(char)
            index += 1
    return "".join(out)


def _unmask(token: str) -> str:
    return "".join(
        chr(ord(c) - _MASK_BASE) if _MASK_BASE <= ord(c) < _MASK_BASE + 128 else c for c in token
    )


def _operators(token: str) -> list[str] | None:
    """A run of punctuation as bash's operators, longest first; None for a word."""
    if not token or not set(token) <= set(_PUNCTUATION):
        return None
    found: list[str] = []
    index = 0
    while index < len(token):
        operator = next(op for op in _OPERATORS if token.startswith(op, index))
        found.append(operator)
        index += len(operator)
    return found

# A heredoc's start, with its delimiter, quoted or not.
_HEREDOC_START = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")


@functools.lru_cache(maxsize=1024)
def _lexable(command: str) -> str:
    """The command with what shlex reads unlike bash taken out, for a reading
    of its own.

    A comment (a `#` that starts a word, outside quotes, up to its line's end),
    an ANSI-C string `$'...'`, whose backslash escapes shlex does not know and
    in which nothing is substituted (it becomes an empty word), and a heredoc's
    body (the lines up to its delimiter, which may hold any text, apostrophes
    included). The rest is copied as it is, quotes and escapes included, for
    shlex to read. Its reading of comments and heredocs is rough (a `#` after
    `$(...)`, a `<<` in arithmetic), and a misread takes out text bash runs, so
    this text is only ever read beside the command as it is
    (_command_write_verbs): it can add a reading, never replace one.
    """
    out: list[str] = []
    pending: list[str] = []  # heredoc delimiters whose bodies start at the next newline
    index = 0
    size = len(command)
    word_start = True
    while index < size:
        char = command[index]
        if char == "\\":
            out.append(command[index : index + 2])
            index += 2
            word_start = False
        elif command.startswith("$'", index):
            end = index + 2
            while end < size and command[end] != "'":
                end += 2 if command[end] == "\\" else 1
            out.append("''")
            index = end + 1
            word_start = False
        elif char in "'\"":
            end = index + 1
            while end < size and command[end] != char:
                end += 2 if char == '"' and command[end] == "\\" else 1
            out.append(command[index : end + 1])
            index = end + 1
            word_start = False
        elif char == "#" and word_start:
            end = command.find("\n", index)
            index = size if end == -1 else end
        elif command.startswith("<<", index) and not command.startswith("<<<", index):
            match = _HEREDOC_START.match(command, index)
            if match:
                pending.append(match.group(2))
                out.append(command[index : match.end()])
                index = match.end()
            else:
                out.append("<<")
                index += 2
            word_start = False
        elif char == "\n":
            out.append("\n")
            index += 1
            word_start = True
            for delimiter in pending:
                while index < size:
                    end = command.find("\n", index)
                    line = command[index : size if end == -1 else end]
                    index = size if end == -1 else end + 1
                    if line.lstrip("\t") == delimiter:
                        break
            pending.clear()
        else:
            out.append(char)
            index += 1
            word_start = char in " \t;&|()<>"
    return "".join(out)


def _quoted_segments(command: str) -> list[list[str]]:
    """The command's segments as quote-aware tokens, or none when it cannot be read.

    The quote-blind splits in _command_write_verbs tear a quoted `;`, `&&` or
    `|` apart (`git ci -m 'fix: a; b'`), and each fragment then tokenizes to
    nothing. shlex in punctuation mode keeps it inside its word.
    """
    return [list(segment) for segment in _cut_segments(command)]


@functools.lru_cache(maxsize=1024)
def _cut_segments(command: str) -> tuple[tuple[str, ...], ...]:
    """The segments _quoted_segments gives, kept: the rules read one text
    several times, and a text nested in others stands in each of them."""
    lexer = _Lexer(_mask_quoted(command), posix=True, punctuation_chars=_PUNCTUATION)
    lexer.whitespace = " \t\r"  # a newline is punctuation, so it ends a segment
    lexer.whitespace_split = True
    lexer.commenters = ""  # shlex would start one mid-word; bash does not
    try:
        tokens = list(lexer)
    except ValueError:
        return ()
    segments: list[list[str]] = [[]]
    for token in tokens:
        operators = _operators(token)
        if operators is None:
            segments[-1].append(_unmask(token))
            continue
        for operator in operators:
            if operator in _CONTROL_OPERATORS:
                segments.append([])
            else:
                segments[-1].append(operator)
    return tuple(tuple(segment) for segment in segments if segment)


def _shell_payload_verbs(
    tokens: list[str], depth: int, scope: _CommandScope | None = None
) -> set[str] | None:
    """Verbs written by the string payload of a `sh -c '…'`-style invocation.

    Returns ``None`` (not an empty set) when the payload cannot be located at
    all, so the caller can fall back to the anywhere-scan instead of reading
    "no payload found" as "no git write here". A LISTED shell wrapper failing
    open is not part of the accepted residual (an UNLISTED one is; see
    test_unlisted_wrapper_is_an_accepted_fail_open), and every other lane that
    cannot honestly read a segment (unbalanced quotes, `$(…)`/backticks)
    already biases toward the deny. This one now matches them.
    """
    if depth >= _MAX_SHELL_DEPTH:
        # The cap is a recursion bound, not a verdict: refusing to look deeper
        # is exactly the "cannot read it" case, so it fails closed too, and a
        # `git` in what it cannot read counts as both verbs (the
        # matches-anywhere scan knows only the literal verbs, not an alias).
        return set(_UNRESOLVED_VERBS) if any(_GIT_WORD.search(t) for t in tokens) else None
    for index, token in enumerate(tokens):
        if _PAYLOAD_FLAG.match(token) and index + 1 < len(tokens):
            return _command_write_verbs(tokens[index + 1], depth + 1, scope)
    return None


def _strip_leading_noise(tokens: list[str]) -> list[str]:
    """Drop leading `VAR=val` assignments, shell keywords, group openers and
    redirections.

    Applied repeatedly because they nest: `if ! FOO=1 git commit …` puts three
    different kinds of noise ahead of the verb. A name after `function`, or
    after `coproc` ahead of a group, names the function, not a command; a
    redirection ahead of the command (`>/dev/null git commit`, `2>&1 git
    commit`, `> out git commit`) is no command either. Every strip here can
    only turn an unclassifiable segment into a classifiable one, so this
    direction is fail-closed by construction.

    One pass over the words, moving an index and copying the rest once: a copy
    per word dropped took time quadratic in a long run of them (a segment that
    opens with thousands of `!`), and a hook past its timeout lets the call
    through.
    """
    index, size = 0, len(tokens)
    # The word at `index`, less any group opener a strip took off its front.
    head = tokens[0] if tokens else ""
    while index < size:
        left = size - index
        bare = head.lstrip(_GROUP_OPENERS)
        redirect = _REDIRECTION.match(head)
        if _ASSIGNMENT.match(head):
            index += 1
        elif bare != head:
            # `(git commit …)`: an opener glued to the command name.
            if bare:
                head = bare
                continue
            index += 1
        elif head == "function" and left > 1:
            index += 2
        elif head == "coproc" and left > 2 and tokens[index + 2] in ("{", "("):
            index += 2
        elif head.lower() in _SHELL_KEYWORDS:
            index += 1
        elif redirect:
            # An operator alone (`>`, `2>&`) takes the next word as its
            # target, unless that word is `git`: a quoted punctuation word
            # (`exec -a ')>' git ci`) reads as an operator here, and the
            # git after it must not be taken for its target.
            alone = redirect.end() == len(head)
            target_is_git = alone and left > 1 and os.path.basename(tokens[index + 1]).lower() == "git"
            index += 2 if alone and not target_is_git else 1
        elif head.isdigit() and left > 1 and _REDIRECTION.match(tokens[index + 1]):
            index += 1  # the descriptor of `2 >&1`, split by the quote-aware reading
        else:
            break
        head = tokens[index] if index < size else ""
    rest = tokens[index:]
    if rest and rest[0] != head:
        rest[0] = head
    return rest


def _token_write_verbs(
    tokens: list[str], depth: int, scope: _CommandScope | None = None
) -> set[str] | None:
    """Classify one tokenized segment: which write verbs would it actually run?

    ``None`` propagates the "cannot honestly read this" signal up to
    :func:`_segment_write_verbs`, which owns the raw segment the fallback needs.

    A loop, not a recursion, over the exec wrappers ahead of the head, and a
    bounded one, as _segment_rebinds bounds its own: a run of a thousand
    wrappers overflowed Python's recursion limit, and a hook that exits on an
    exception makes no decision, so the command went through. Past
    _MAX_WRAPPERS wrappers the reading stops, and the segment counts as both
    verbs whatever follows: a search of the unread words for a `git` would
    miss one that bash spells only once it removes quotes (`bash -c 'g""it
    commit'`, `G''IT commit`), which reading them finds.
    """
    wrappers = 0
    while True:
        tokens = _strip_leading_noise(tokens)
        if not tokens:
            return set()
        head = os.path.basename(tokens[0]).lower()
        if head == "git":
            index = _git_subcommand_index(tokens[1:])
            if index is None:
                return set()
            if tokens[1 + index].lower() in _WRITE_VERBS:
                return {tokens[1 + index].lower()}
            return _unknown_subcommand_verbs(tokens[1 + index], scope)
        if head in _SHELL_WRAPPERS:
            return _shell_payload_verbs(tokens[1:], depth, scope)
        if head == "eval":
            # `eval` runs its arguments, joined, as a command of its own, after a
            # `--` it skips.
            if depth >= _MAX_SHELL_DEPTH:
                return set(_UNRESOLVED_VERBS) if any(_GIT_WORD.search(t) for t in tokens) else None
            args = tokens[2:] if tokens[1:2] == ["--"] else tokens[1:]
            return _command_write_verbs(" ".join(args), depth + 1, scope)
        if head not in _EXEC_WRAPPERS:
            return set()
        wrappers += 1
        if wrappers > _MAX_WRAPPERS:
            return set(_UNRESOLVED_VERBS)
        # Every wrapper has its own option grammar (`timeout 30 …`, `nice -n 10
        # …`, `sudo -u u …`, `stdbuf -oL …`), and modelling them one by one is
        # exactly how a LISTED wrapper turns into a fail-open. So read the rest
        # of the segment again from the first token that could start a command,
        # biased toward finding the git, not toward parsing the wrapper.
        for index in range(1, len(tokens)):
            name = os.path.basename(tokens[index]).lower()
            if name in ("git", "eval") or name in _SHELL_WRAPPERS or name in _EXEC_WRAPPERS:
                tokens = tokens[index:]
                break
        else:
            return set()


def _anywhere_write_verbs(segment: str) -> set[str]:
    """Fail-closed fallback: the legacy scan for the verb anywhere in a segment."""
    match = _GIT_WRITE_ANYWHERE.search(segment)
    return {match.group("verb").lower()} if match else set()


def _body_verbs(segment: str, depth: int, scope: _CommandScope | None) -> set[str]:
    """The write verbs of each substitution body in the segment, each read as a
    command of its own, once per body and depth; past the depth cap, both verbs
    for a `git` the guard cannot read deeper."""
    if depth >= _MAX_SHELL_DEPTH:
        return set(_UNRESOLVED_VERBS) if _GIT_WORD.search(segment) else set()
    verbs: set[str] = set()
    for body in _substitution_bodies(segment):
        if scope is None:
            verbs |= _command_write_verbs(body, depth + 1, scope)
            continue
        key = (body, depth)
        if key not in scope.bodies:
            scope.bodies[key] = set()  # a body that holds itself stops here
            scope.bodies[key] = _command_write_verbs(body, depth + 1, scope)
        verbs |= scope.bodies[key]
    return verbs


def _without_comments(segment: str) -> str:
    """The segment with its line continuations joined and each line's trailing
    `#` comment, and a trailing backslash, taken out. Read quote-blind, so it
    can cut a quoted `#` too: it is only ever an extra reading."""
    lines = segment.replace("\\\n", " ").split("\n")
    return "\n".join(re.sub(r"(^|\s)#.*$", r"\1", line) for line in lines).rstrip().rstrip("\\")


def _uncommented_verbs(segment: str, depth: int, scope: _CommandScope | None) -> set[str]:
    """The verbs of the segment read without its comments, when it does not
    tokenize as it is: an apostrophe in a trailing comment (`git ci # it's`)
    leaves no tokens, and the matches-anywhere scan knows no alias."""
    stripped = _without_comments(segment)
    if stripped == segment:
        return set()
    try:
        tokens = _tokenize(stripped)
    except ValueError:
        return set()
    return _token_write_verbs(tokens, depth, scope) or set()


def _segment_write_verbs(segment: str, depth: int, scope: _CommandScope | None = None) -> set[str]:
    if any(marker in segment for marker in _SUBSTITUTION_MARKERS):
        # The real command hides inside the substitution; anchoring would read
        # the outer word and allow it. Fall back rather than fail open. Each
        # substitution's body is classified as a command of its own, and the
        # outer words too where they tokenize, so a git alias inside one
        # (`echo "$(git ci)"`) or around one (`git ci -m "$(date)"`) is seen.
        verbs = _anywhere_write_verbs(segment) | _body_verbs(segment, depth, scope)
        try:
            tokens = _tokenize(segment)
        except ValueError:
            return verbs | _uncommented_verbs(segment, depth, scope)
        return verbs | (_token_write_verbs(tokens, depth, scope) or set())
    # An output process substitution's body is a command too. It is read on its
    # own, not through the matches-anywhere scan, which would deny a read whose
    # words name a verb (`git log --grep=push > >(cat)`).
    verbs = _body_verbs(segment, depth, scope) if ">(" in segment else set()
    try:
        tokens = _tokenize(segment)
    except ValueError:
        # Unbalanced quotes: there are no trustworthy tokens, so fall back to
        # the legacy scan rather than wave the segment through, and read the
        # segment once more without its comments. Letting the exception escape
        # would exit non-zero, which is neither a clean allow nor a clean deny.
        return verbs | _anywhere_write_verbs(segment) | _uncommented_verbs(segment, depth, scope)
    found = _token_write_verbs(tokens, depth, scope)
    if found is None:
        # A listed shell wrapper whose payload could not be located. Same
        # treatment as the two lanes above: scan the raw segment rather than
        # let an unreadable invocation classify as carrying no write.
        return verbs | _anywhere_write_verbs(segment)
    return verbs | found


def _command_write_verbs(command: str, depth: int, scope: _CommandScope | None = None) -> set[str]:
    verbs: set[str] = set()
    # Classified under BOTH separator sets, unioned. Neither alone is safe:
    #
    #   - Without the newline, `printf ok > .tests-ran-1\ngit commit -m x` is one
    #     segment led by `printf`, which anchors to nothing and waves through a
    #     real commit, bypassing the protected-branch, tests-ran, freshness AND
    #     empty-index gates in a single Bash call.
    #   - With ONLY the newline set, the split is quote-blind, so a newline inside
    #     a quoted argument that sits between `git` and its verb
    #     (`git -c foo.bar="a\nb" commit -m x`, and every other
    #     `_GIT_VALUE_OPTIONS` form) tears the command into two fragments that
    #     each fail to tokenize and each miss the newline-anchored fallback
    #     regex: a real commit, allowed.
    #
    # Unioning makes the result a strict SUPERSET of what the separator-only set
    # detects, so this cannot classify less than it did before the newline was
    # added. That property is what is being bought here, and it is why this is a
    # union rather than one cleverer regex: a quote-aware splitter would be a
    # second hand-rolled shell parser whose every disagreement with `shlex` is a
    # new fail-open, and getting it wrong in the do-not-split direction silently
    # restores the newline bypass above.
    #
    #   - Neither of those two sets matches a LONE `&`, which is a real bash
    #     separator (background-then-continue), so `npm run build & git commit`
    #     stayed ONE segment led by `npm` and was waved through. It gets its own
    #     set rather than an `&` bolted onto the two above, for the same reason
    #     the newline did: splitting on `&` is quote-blind too, so
    #     `git -c a.b='x&y' commit -m z` would tear into two fragments that each
    #     fail to tokenize AND each miss the fallback regex (fragment one has no
    #     verb, fragment two has no `git`), turning a deny into an allow. Added
    #     as a third member of the union, it can only ever classify MORE.
    #
    # The `\|\|` alternative must precede `\|` so `||` is consumed whole, and
    # `&&` must precede `&` for the same reason. `\r` rides along with `\n` for
    # CRLF-authored commands.
    for separators in (
        r"&&|\|\||;|\|",
        r"&&|\|\||;|\||\n|\r",
        r"&&|\|\||;|\||&|\n|\r",
    ):
        for segment in re.split(separators, command):
            verbs |= _segment_write_verbs(segment, depth, scope)
    # Quote-aware readings join the union: they keep a quoted separator inside
    # its word (`git ci -m 'fix: a; b'`), which the three quote-blind splits
    # tear into fragments that classify as nothing, and like them they can
    # only add verbs. One reads the command as it is; the other reads it with
    # what shlex cannot lex taken out (_lexable: a comment holding an
    # apostrophe, `$'...'`, a heredoc body), and adds to the first, never
    # replaces it. A text shlex cannot read adds none.
    lexable = _lexable(command)
    for text in (command,) if lexable == command else (command, lexable):
        for tokens in _quoted_segments(text):
            verbs |= _token_write_verbs(tokens, depth, scope) or set()
    return verbs


def _classify(command: str) -> tuple[set[str], list[str]]:
    """The {'commit','push'} subset the command would perform, and the git
    subcommands that are not git's own it counted as both, for the git gates'
    deny hint (_unknown_hint)."""
    scope = _CommandScope(command)
    return _command_write_verbs(command, 0, scope), list(scope.unknown)


def _git_writes(command: str) -> set[str]:
    """Return the {'commit','push'} subset the command would perform.

    Classifies each shell segment independently, so a chained
    `git add && git commit` is still caught. A git subcommand that is not one
    of git's own counts as both (_unknown_subcommand_verbs).
    """
    return _classify(command)[0]


def _unknown_hint(names: list[str]) -> str:
    """The note a git gate's deny adds when the command runs a subcommand that
    is not git's own: it may be why the command was denied, and what to do."""
    if not names:
        return ""
    shown = ", ".join(f"`git {name}`" for name in names[:3])
    return (
        f" Note: this command runs {shown}, which is not one of git's built-in "
        "commands, so this guard counts it as a commit and a push: it cannot tell "
        "what an alias runs. If that is why it was denied, run the git command an "
        "alias stands for, or an external command by its own name (`git-lfs pull` "
        "for `git lfs pull`)."
    )


# --- Marker freshness -------------------------------------------------------
# A tests-ran marker proves that a suite once ran green. Nothing in a bare
# existence check stops that marker from being REPLAYED: written against an
# earlier code state, or left over from a previous story, it satisfies the check
# forever. So the marker carries the commit the story started from, and this
# clause requires it to equal the SHA the story recorded.
#
# Both sides are read as strings from files that already exist for other
# reasons, so this costs two file reads and one comparison, no `git rev-parse`.
# That is not an optimization: recomputing the SHA here would compare against a
# HEAD that has already moved on any story that commits more than once, and
# would deny its second commit. Read, never derive.

_MARKER_BASELINE_RE = re.compile(r"^baseline=(.*)$", re.MULTILINE)


def _marker_baseline_sha(marker: Path) -> str | None:
    """The SHA on the marker's FIRST `baseline=` line, whitespace-stripped.

    None when the marker cannot be read at all or carries no such line, both
    of which the caller treats as a deny, not as "check not applicable".
    """
    try:
        text = _Bounded(marker).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    match = _MARKER_BASELINE_RE.search(text)
    return match.group(1).strip() if match else None


def _recorded_baseline_sha(baseline: Path) -> str | None:
    """The story's recorded baseline SHA, read verbatim off its own file.

    Deliberately NOT `git rev-parse HEAD`: the story is anchored to where it
    started, and HEAD walks away from that as soon as the story's first commit
    lands.
    """
    try:
        return baseline.read_text(encoding="utf-8").strip() or None
    except (OSError, UnicodeDecodeError):
        return None


def _marker_freshness_gate(marker: Path, baseline: Path) -> None:
    """Deny a commit whose tests-ran marker was not written for this baseline.

    Fail closed on both absences. There is no inert path here (unlike the
    un-skip proof's unset-env case): a marker that cannot be tied to a baseline
    is exactly the replayed marker this clause exists to refuse, so "cannot
    tell" and "does not match" get the same answer.
    """
    marker_sha = _marker_baseline_sha(marker)
    if marker_sha is None:
        _deny(
            "Marker-freshness guard: refusing `git commit` \u2014 the tests-ran "
            f"marker {marker} carries no `baseline=<sha>` line, so it cannot be "
            f"tied to the commit this story started from ({baseline}) and may "
            "be a marker replayed from an earlier code state. Failing closed. "
            "Re-run the story's test/lint/build to green, then rewrite "
            f"{marker} with a `baseline=<sha>` line copied verbatim from "
            f"{baseline}, then commit. The rewrite must be its own, prior tool "
            "call: this guard pre-evaluates the command string, so a marker "
            "written in the same compound command as the commit does not exist "
            "yet when the commit is evaluated."
        )
    baseline_sha = _recorded_baseline_sha(_Bounded(baseline))
    if baseline_sha is None:
        _deny(
            "Marker-freshness guard: refusing `git commit` \u2014 this story's "
            f"recorded baseline {baseline} is missing or unreadable, so the "
            f"tests-ran marker {marker} cannot be checked against it. Failing "
            "closed. If this story has already committed, restore that file "
            "(the full 40-hex commit this story started from, one line); if it "
            "has not yet committed \u2014 a fresh story at a resume boundary never "
            "had one \u2014 write it now from `git rev-parse HEAD` exactly as step 0 "
            "does. Then re-run the story's test/lint/build to green, rewrite "
            f"{marker} with a `baseline=<sha>` line copied verbatim from it, "
            "and commit \u2014 each write its own, prior tool call, never chained "
            "into the commit command."
        )
    if marker_sha != baseline_sha:
        _deny(
            "Marker-freshness guard: refusing `git commit` \u2014 the tests-ran "
            f"marker {marker} records baseline={marker_sha}, but this story's "
            f"recorded baseline {baseline} is {baseline_sha}. The marker was "
            "written against a different code state, so it proves nothing "
            "about the tree being committed now. Re-run the story's "
            f"test/lint/build to green, then rewrite {marker} with a "
            f"`baseline=<sha>` line copied verbatim from {baseline} (copied, "
            "never re-derived from `git rev-parse HEAD` \u2014 the baseline does "
            "not move while the story runs), then commit. The rewrite must be "
            "its own, prior tool call: the guard pre-evaluates the command "
            "string, so a marker written in the same compound command as the "
            "commit does not exist yet when the commit is evaluated."
        )


# --- Un-skip proof ----------------------------------------------------------
# In production the story's atdd-checklist is the ground truth for which files
# carry its acceptance tests. This clause reads the STAGED post-image of each of
# them and refuses a commit that would capture a still-skipped acceptance test.
# It asserts absence in the blob being committed, so it holds on a story's first
# commit as well as on later ones; it is not a diff of "was the marker removed".

_SKIP_TOKEN = "test.skip("

# Path-shaped tokens naming a JS/TS acceptance-test file. Deliberately loose on
# the leading segment ({project-root}/…, an absolute path, a bare relative one)
# and strict on the extension, so prose around the paths is not mistaken for one.
# A match starts only where a token starts (the lookbehind): the leftmost match
# of a token starts there anyway, and a scan that tried each later character of
# a long token again would take time growing with the square of its length.
_TEST_FILE = re.compile(
    r"""(?<![^\s`'"()\[\],])[^\s`'"()\[\],]+\.(?:spec|test)\.(?:[cm]?[jt]sx?)\b"""
)


def _checklist_test_files(text: str) -> list[str]:
    """Every acceptance-test path the checklist names, in order, deduplicated, in time linear in their count."""
    found: list[str] = []
    seen: set[str] = set()
    for match in _TEST_FILE.finditer(text):
        token = match.group(0)
        if token not in seen:
            seen.add(token)
            found.append(token)
    return found


# TEA's ATDD writes the test files it scaffolded to the checklist's
# `generatedTestFiles` frontmatter (step-04c sets it, step-05 keeps it). Its
# prose and tables also cite files the story only read (`inputDocuments`), bare
# `file::case` references, globs and partial paths, none of which `git show :`
# can read, so when that list names a test file it is the whole set. A
# checklist with no such list (hand-written, or older) is scanned whole, as is
# one whose list names no JS/TS test file (TEA starts it as `[]`).
_LISTED_KEY = re.compile(r"generatedTestFiles\s*:(.*)$")


def _strip_comment(
    line: str, quote: str = "", depth: int = 0, start: bool = True
) -> tuple[str, str, int, bool]:
    """`line` up to its YAML comment, the quote still open at its end, and how
    many `[` or `{` collections are still open there.

    A `#` starts a comment at the start of the line or after whitespace, and
    only outside a single- or double-quoted scalar, so the `#3` of
    `['a.spec.ts (AC #3)', 'b.spec.ts']` cuts off neither the rest of its
    entry nor the entry after it. A quote opens a scalar only where one may
    start: at the start of the line, after a `- `, `? ` or `: ` indicator, or
    inside a `[` or `{` collection after its opening bracket or a `,`. So the
    `'` of a plain `it's`, or of a plain block entry's `(AC 2, 'til done)`,
    opens nothing. `quote` and `depth` are what the line before left open,
    since a quoted scalar or a collection may run over lines.
    """
    # whether a scalar may start here; inside a flow collection a line break
    # is only whitespace, so the line before decides it
    start = not quote and (start or depth == 0)
    i = 0
    while i < len(line):
        char = line[i]
        if quote:
            if char == "\\" and quote == '"':
                i += 1  # an escaped character, such as \"
            elif char == quote == "'" and line[i + 1:i + 2] == "'":
                i += 1  # '' is a quote inside a single-quoted scalar
            elif char == quote:
                quote = ""
        elif char == "#" and (i == 0 or line[i - 1].isspace()):
            return line[:i], "", depth, start
        elif char in "'\"" and start:
            quote, start = char, False
        elif char in "&!" and start:
            while i + 1 < len(line) and not line[i + 1].isspace():
                i += 1  # a node property: a node may still start after it
        elif not char.isspace():
            spaced = i + 1 == len(line) or line[i + 1].isspace()
            indicator = spaced and (char == ":" or (start and char in "-?"))
            opens = char in "[{" and (start or depth > 0)
            if opens:
                depth += 1
            elif char in "]}" and depth:
                depth -= 1
            start = opens or (char == "," and depth > 0) or indicator
        i += 1
    return line, quote, depth, start


def _listed_test_files(text: str) -> list[str] | None:
    """The acceptance-test paths the checklist's `generatedTestFiles` lists.

    None when the checklist has no frontmatter or its frontmatter has no such
    key. Raises ValueError, saying what is wrong, when the key is there but its
    value is not a list this reader can take apart: `- ` items on the lines
    under it, or a `[...]` list on one line or several. Comments are cut off
    as _strip_comment reads them, so a `#` in a quoted note keeps the rest of
    its line, and a line a quoted entry or an open `[` list runs onto, even at
    column 0, continues it. Entries go through _TEST_FILE, so a listed source file, a Rust
    test or a note in parentheses after a path is not read as an
    acceptance-test file.
    """
    lines = text.lstrip("\ufeff").splitlines()
    if not lines or lines[0].rstrip() != "---":
        return None
    end = next(
        (i for i in range(1, len(lines)) if lines[i].rstrip() in ("---", "...")),
        None,
    )
    if end is None:
        return None
    block = lines[1:end]
    keys = [i for i, line in enumerate(block) if _LISTED_KEY.match(line)]
    if not keys:
        return None
    if len(keys) > 1:
        raise ValueError("the key appears more than once")
    key_line, quote, depth, start = _strip_comment(block[keys[0]])
    inline = _LISTED_KEY.match(key_line).group(1).strip()
    # Each entry as the parts of the lines it runs over, joined once at the end: a quoted entry carried over many
    # lines costs time linear in its length.
    parts: list[list[str]] = []
    for line in block[keys[0] + 1:]:
        carried, nested = quote, depth
        item, quote, depth, start = _strip_comment(line, quote, depth, start)
        item = item.strip()
        if not item:
            continue
        if carried and parts:
            parts[-1].append(item)  # the quoted entry the line before left open
            continue
        if not line[0].isspace() and not nested and not item.startswith(("-", "]")):
            break  # the next key; a `- ` item, a `]` or a line in an open list may sit at column 0
        parts.append([item])
    items = [" ".join(entry) for entry in parts]
    if inline or (items and items[0].startswith("[")):
        flow = " ".join([inline, *items]).strip()
        if not flow.startswith("["):
            raise ValueError("its value is not a list")
        if not flow.endswith("]"):
            raise ValueError("its `[` list is not closed by `]`")
        return _checklist_test_files(flow[1:-1])
    if any(not item.startswith("-") for item in items):
        raise ValueError("a line under it is not a `- ` item")
    return _checklist_test_files("\n".join(item[1:] for item in items))


def _repo_relative(raw: str, cwd: str | None) -> str:
    """Normalize a checklist entry to the repo-relative form `git show :` needs.

    Checklist entries may be `{project-root}`-prefixed or absolute; `git show :`
    accepts neither. Anything that still cannot be made repo-relative is passed
    through unchanged so the read fails loudly rather than being skipped.
    """
    text = raw.replace("\\", "/")
    if "{project-root}" in text:
        return text.split("{project-root}", 1)[1].lstrip("/")
    if text.startswith("./"):
        text = text[2:]
    if text.startswith("/") and cwd:
        try:
            return str(Path(text).relative_to(Path(cwd)))
        except ValueError:
            return text
    return text


def _staged_blob(path: str, cwd: str | None) -> tuple[bool, str]:
    """Return (readable, staged content) for one path via `git show :<path>`.

    `:<path>` addresses the index, i.e. the bytes this commit would write for
    a staged path. An intent-to-add entry is the exception: it reads as the
    empty blob with exit 0, and the commit leaves it out, so _git_write_gates
    refuses any commit while the index holds one before this read runs.
    readable is False when the probe could not answer at all (git missing,
    timeout, path not in the index), and when the staged content is larger
    than _READ_BOUND, whose size `git cat-file -s` gives before anything of
    it is read: the caller fails closed on it.
    """
    try:
        size = git_call(
            ["git", "cat-file", "-s", f":{path}"],
            cwd=cwd or None,
            write=False,
            text=True,
            timeout=10,
        )
        if not size.stdout.strip().isdigit() or int(size.stdout) > _READ_BOUND:
            return False, ""
        out = git_call(
            ["git", "show", f":{path}"],
            cwd=cwd or None,
            write=False,
            timeout=10,
        )
    except (OSError, subprocess.SubprocessError):
        return False, ""
    if out.returncode != 0:
        return False, ""
    # The staged file's bytes, read as UTF-8 whatever the locale's codec (on
    # Windows, the ANSI code page), so the skip marker is found as written.
    return True, out.stdout.decode("utf-8", "replace")


def _unskip_gate(cwd: str | None, story: str | None) -> None:
    """Deny a commit whose staged acceptance tests still carry the skip marker.

    Scope, in order:
      - test-artifacts root unresolvable (env unset) -> out of scope, note only.
      - no story id -> nothing to look up.
      - no checklist for this story -> inert. That is the `--light` profile,
        where acceptance tests are not generated at all.
      - checklist present but unreadable -> deny (in scope, cannot verify).
      - `generatedTestFiles` present but not readable as a list -> deny.
      - checklist naming no acceptance-test file -> inert. Doc-only and refactor
        stories are legitimate and must not be blocked.
    The files are the JS/TS test paths `generatedTestFiles` lists, or, when it
    is absent or lists none, every such path the checklist's text names.
    Every enumerated file is read from the index whether or not this commit
    touched it: the checklist, not the diff, says what the story must deliver.
    """
    tests_root = _test_artifacts()
    if tests_root is None and _kernel_values() is not None:
        _note(
            f"Un-skip proof: the segment record {_values_record()}, which the "
            "guard armed in the kernel start form takes TEA's test-artifacts "
            "root from, holds none, so the staged acceptance-test check is out "
            "of scope for this commit and made no decision. A segment launch "
            "records the root from preflight's `--workflow-values` "
            "(`test_artifacts`). Add no environment assignment to the guard's "
            "hook command: in the kernel start form the guard reads none."
        )
        return
    if tests_root is None:
        _note(
            "Un-skip proof: ULTRACODE_TEST_ARTIFACTS is unset, so the staged "
            "acceptance-test check is out of scope for this commit and made no "
            "decision. Inject it on the guard's hook command (preflight step 5) "
            "to arm the check."
        )
        return
    if not story:
        return

    checklist = tests_root / f"atdd-checklist-{story}.md"
    if not checklist.is_file():
        return  # no acceptance tests for this story: nothing to prove
    try:
        text = _Bounded(checklist).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        _deny(
            "Un-skip proof: refusing `git commit` \u2014 the acceptance-test "
            f"checklist {checklist} exists but could not be read, so the staged "
            "acceptance tests cannot be verified un-skipped. Failing closed. "
            "Repair or regenerate the checklist, then commit."
        )

    try:
        listed = _listed_test_files(text)
    except ValueError as problem:
        _deny(
            "Un-skip proof: refusing `git commit` because the `generatedTestFiles` "
            f"list in the frontmatter of {checklist} cannot be read ({problem}), "
            "so the story's acceptance-test files cannot be enumerated. Failing "
            "closed. Rewrite it as a YAML list, one repo-relative path per "
            "`- '<path>'` line, in a prior, SEPARATE tool call, then commit."
        )
    source = (
        f"the generatedTestFiles list of {checklist.name}" if listed else checklist.name
    )
    entries = listed or _checklist_test_files(text)
    files = [_repo_relative(entry, cwd) for entry in entries]
    if not files:
        return  # checklist names no acceptance-test file (doc-only story)

    still_skipped: list[str] = []
    for rel in files:
        readable, blob = _staged_blob(rel, cwd)
        if not readable:
            _deny(
                "Un-skip proof: refusing `git commit` \u2014 `git show :"
                f"{rel}` failed, or that content is larger than {_READ_BOUND:,} "
                "bytes, the most the guard reads, so the staged content of an acceptance-test "
                f"file named by {source} could not be read. Failing "
                "closed. Stage that file (`git add <path>`) in a prior, "
                "SEPARATE tool call, or fix the path the checklist names."
            )
        if _SKIP_TOKEN in blob:
            still_skipped.append(rel)
    if still_skipped:
        _deny(
            "Un-skip proof: refusing `git commit` \u2014 the staged content of "
            f"{', '.join(still_skipped)} still contains `{_SKIP_TOKEN}`, so this "
            "commit would capture a story whose acceptance tests are skipped "
            "rather than green. Un-skip every acceptance test the checklist "
            f"({checklist.name}) enumerates, drive them to green, restage those "
            "paths in a prior, SEPARATE tool call, then commit."
        )


# --- Cross-Session Recall gate ----------------------------------------------
# While a UCG run is active, nothing reaches claude-mem, and only the pinned
# recall scripts reach the local run store or change the latch. The run is
# signalled by a machine latch written at Stage 1 Ingest and removed at every
# terminal (Finalize, a preflight STOP, the headless envelope path) by
# `mem_recall.py unlatch`. Its presence arms this gate, not any env flag and
# not its colour: a present latch counts as live. The guard reads no clock and
# detects no dead run, so a latch a dead run left behind keeps denying until
# the next Stage 1 replaces it or the user deletes it by hand, and every deny
# it causes names it and tells the person how to clear it.

_MEM_STATE_FILENAME = ".mem-state.json"

# A claude-mem MCP call is one of two segment-exact forms:
#   plugin-install form: mcp__plugin_claude-mem_<server-seg>__<op>
#       the trailing '_' after 'plugin_claude-mem' blocks plugin_claude-memoir_*
#   bare-server form:    mcp__claude-mem__<op>  (also claude_mem; exact segment)
# Claude Code writes `_` in a tool name for any character of the server name
# outside letters, digits, `_` and `-` (_MCP_NAME_UNSAFE), so the plugin's
# server segment may hold a `_` (a server key `mem.search` or `mem_search`).
# Case-exact on purpose (real tool names are lowercase); missing/empty -> no match.
_CLAUDE_MEM_SERVER_NAME = r"(?:plugin_claude-mem_[A-Za-z0-9_-]+|claude[-_]mem)"
_CLAUDE_MEM_TOOL = re.compile(rf"^mcp__{_CLAUDE_MEM_SERVER_NAME}__.+$")
_MCP_NAME_UNSAFE = re.compile(r"[^A-Za-z0-9_-]")


# The client's own MCP resource tools reach a server named in their `server`
# input rather than in the tool name. That input is the server's own name,
# `plugin:claude-mem:<server>` for the plugin install, so it is matched as the
# tool name spells it: a server whose tools the form above denies is
# claude-mem's. A listing that names no server lists every server's resources,
# claude-mem's included.
_MCP_RESOURCE_TOOLS = frozenset(
    {"ListMcpResourcesTool", "ReadMcpResourceTool", "ReadMcpResourceDirTool"}
)
_MCP_LIST_RESOURCES = "ListMcpResourcesTool"
_CLAUDE_MEM_SERVER = re.compile(rf"^{_CLAUDE_MEM_SERVER_NAME}$")


def _mem_state_path(impl: Path | None) -> Path | None:
    return (impl / _MEM_STATE_FILENAME) if impl is not None else None


def _is_claude_mem_tool(tool_name: object) -> bool:
    """True iff tool_name is a claude-mem MCP call (segment-exact dual form)."""
    if not isinstance(tool_name, str) or not tool_name:
        return False
    return _CLAUDE_MEM_TOOL.match(tool_name) is not None


def _claude_mem_resource_server(tool_name: object, tool_input: dict) -> str | None:
    """The claude-mem server an MCP resource read or listing names, or None."""
    if tool_name not in _MCP_RESOURCE_TOOLS:
        return None
    server = tool_input.get("server")
    if isinstance(server, str) and _CLAUDE_MEM_SERVER.match(_MCP_NAME_UNSAFE.sub("_", server)):
        return server
    return None


# --- The latch, read the way lib/mem_common.py reads it ----------------------
# This hook imports nothing from lib/ (module docstring), so it keeps its own
# copy of mem_common.read_state() and mem_common.latch_view(). The two must
# read one latch file the same way: the parity test in test_guard_pretooluse.py
# drives both over one corpus of latch files, resolved store path included, so
# a change to either side reds until it is made to both.

_LATCH_V2 = 2
_STORE_BACKEND = "jsonl"

# A real latch is a few hundred bytes. The latch is opened without blocking (a
# FIFO there would otherwise hold this read until the hook timed out) and a
# latch past this size reads as unreadable. Only a hostile file differs from
# mem_common.read_state() here, which would block or read on.
_LATCH_READ_CAP = 1 << 20

# mem_common._MAX_JSON_DEPTH: a latch that nests lists and objects deeper
# than this reads as unreadable, on every Python, as read_state() reads it.
_MAX_JSON_DEPTH = 32


def _nested_too_deep(value: object) -> bool:
    """mem_common.nested_too_deep(): True when ``value`` nests lists and
    objects deeper than _MAX_JSON_DEPTH. Walked without recursion, so the
    check itself can never raise."""
    pending = [(value, 1)]
    while pending:
        item, depth = pending.pop()
        if isinstance(item, dict):
            children = item.values()
        elif isinstance(item, list):
            children = item
        else:
            continue
        if depth > _MAX_JSON_DEPTH:
            return True
        pending.extend((child, depth + 1) for child in children)
    return False


def _latch_present(state_path: Path) -> bool:
    """True when anything sits at the latch path, or when that cannot be told.

    Only a clean "no such file" reads as absent (no active run). Any other
    failure to look may hide a latch, so it reads as present: fail closed. A
    present latch that cannot be read or parsed still arms the claude-mem deny.
    """
    try:
        os.lstat(state_path)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except (OSError, ValueError):
        return True
    return True


def _read_latch(state_path: Path) -> dict | None:
    """mem_common.read_state(): the latch object, or None. Never raises.

    Missing, unreadable, blank, unparseable and non-object latches all read as
    None, and so does one nested deeper than _MAX_JSON_DEPTH, whatever the
    Python. It also swallows the errors a hostile path can raise (a NUL in the
    path, a folder), opens the latch without blocking and reads at most
    _LATCH_READ_CAP bytes: an exception or a hang here would end with no
    decision at all.
    """
    flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    try:
        fd = os.open(state_path, flags)
    except (OSError, ValueError):
        return None
    try:
        chunks: list[bytes] = []
        size = 0
        while size <= _LATCH_READ_CAP:
            chunk = os.read(fd, _LATCH_READ_CAP + 1 - size)
            if not chunk:
                break
            chunks.append(chunk)
            size += len(chunk)
    except OSError:
        return None
    finally:
        os.close(fd)
    if size > _LATCH_READ_CAP:
        return None
    text = b"".join(chunks).decode("utf-8", errors="replace")
    if not text.strip():
        return None
    try:
        data = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if _nested_too_deep(data):
        return None
    return data if isinstance(data, dict) else None


def _is_int(value: object) -> bool:
    """True for a real int (bool is an int subclass and is not one here)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _latch_store_path(value: object) -> Path | None:
    """mem_common._latch_store_path(): a latch's `store` as an absolute path.

    Taken as written (the latch holds the resolved root, which may carry a
    `$` or braces of its own); only a leading `~` is expanded. Anything that is
    not then absolute, a string holding a NUL, or a non-string reads as None.
    """
    if not isinstance(value, str) or not value or "\0" in value:
        return None
    try:
        path = Path(value).expanduser() if value.startswith("~") else Path(value)
        if not path.is_absolute():
            return None
        return Path(os.path.abspath(path))
    except (RuntimeError, ValueError):
        return None


def _latch_view(state: object) -> dict:
    """mem_common.latch_view(): how a latch reads, version and colour.

    {"latch_version": int|None, "store_ok": bool, "store": str|None,
     "run_id": object, "recall": object}. `store` is set for a v2 latch whose
    `store` is an absolute path, whatever its colour; `store_ok` is green only
    for a v2 latch with store_ok literally true, the jsonl backend, recall on
    and a store. A v1 latch, any other version and a non-object read as red
    with no store.
    """
    if not isinstance(state, dict):
        return {
            "latch_version": None,
            "store_ok": False,
            "store": None,
            "run_id": None,
            "recall": None,
        }
    version = state.get("latch_version")
    version = version if _is_int(version) else None
    store: Path | None = None
    green = False
    if version == _LATCH_V2:
        store = _latch_store_path(state.get("store"))
        green = (
            state.get("store_ok") is True
            and state.get("backend") == _STORE_BACKEND
            and state.get("recall") == "on"
            and store is not None
        )
    return {
        "latch_version": version,
        "store_ok": green,
        "store": None if store is None else str(store),
        "run_id": state.get("run_id"),
        "recall": state.get("recall"),
    }


# --- Store-path rule ----------------------------------------------------------
# A latch naming a usable store arms one more deny: a model tool call that
# names the store path. Each file tool is read on the keys it names a path in;
# `file_path` and `path` are read for every one of them, as the gate read them
# before the store existed. A relative `pattern` or `glob` is taken against the
# tool's own `path` as well as against the cwd.
#
# "Names" is read wide, and every widening is on the deny side: the store root
# found anywhere inside a word (`-o<store>`, `@<store>`, `file://<store>`), a
# word or a piece of one that resolves under it as written or with its
# symlinks resolved, a brace expansion or a glob that can match it, and the
# home and working-folder spellings a shell expands. The same matching finds a
# path, glob or brace expansion that reaches claude-mem's own folder under a
# home, beside the literal `.claude-mem` check.

_PATH_KEYS = ("file_path", "path")
_TOOL_EXTRA_KEYS = {
    "Read": (),
    "Write": (),
    "Edit": (),
    "MultiEdit": (),
    "NotebookEdit": ("notebook_path",),
    "Glob": ("pattern",),
    "Grep": ("glob",),
}
_PATTERN_KEYS = frozenset({"pattern", "glob"})

# The three separator sets _command_write_verbs splits a command under, kept
# equal to them by a test. Each one exposes a segment the others can leave
# inside an exempt-looking one (a newline, a lone `&`), so a segment that names
# the store is looked for under all three.
_STORE_SEPARATOR_SETS = (
    r"&&|\|\||;|\|",
    r"&&|\|\||;|\||\n|\r",
    r"&&|\|\||;|\||&|\n|\r",
)

# $HOME, ${HOME} and %USERPROFILE%, and the same three spellings of the other
# variable: every one is read as each home folder this process knows of, so a
# spelling the shell expands one way is not missed for being read another. A
# `${HOME<op>...}` form (`${HOME:-x}`, `${HOME%/}`) reads as the home too.
_HOME_VAR = re.compile(
    r"\$\{(?:HOME|USERPROFILE)(?:[^}A-Za-z0-9_][^}]*)?\}"
    r"|\$(?:HOME|USERPROFILE)(?![A-Za-z0-9_])"
    r"|%(?:HOME|USERPROFILE)%",
    re.IGNORECASE,
)

# $PWD and ${PWD...}, read as the event's cwd, as a leading `~+` is, and the
# `$(pwd)` and backtick `pwd` substitutions that print it.
_PWD_VAR = re.compile(
    r"\$\{PWD(?:[^}A-Za-z0-9_][^}]*)?\}|\$PWD(?![A-Za-z0-9_])"
    r"|\$\(\s*pwd(?:\s+-[LP])?\s*\)|`\s*pwd(?:\s+-[LP])?\s*`"
)

# A bash extglob group, ?(...) *(...) +(...) @(...) !(...), read as a `*`
# standing for whatever it matches: a wider match, never a narrower one.
_EXTGLOB = re.compile(r"[?*+@!]\([^()]*\)")

# Bash ANSI-C quoting, $'...', whose escapes can spell any character. Such a
# word is read decoded as well, so `$'\x2f'` counts as `/`.
_ANSI_C = re.compile(r"\$'((?:[^'\\]|\\.)*)'", re.DOTALL)
_ANSI_C_ESCAPE = re.compile(
    r"\\(x[0-9A-Fa-f]{1,2}|u[0-9A-Fa-f]{1,4}|U[0-9A-Fa-f]{1,8}|[0-7]{1,3}|c.|.)",
    re.DOTALL,
)
_ANSI_C_SIMPLE = {
    "a": "\a",
    "b": "\b",
    "e": "\x1b",
    "E": "\x1b",
    "f": "\f",
    "n": "\n",
    "r": "\r",
    "t": "\t",
    "v": "\v",
}

# Quotes and backslashes, taken out before the literal `.claude-mem` check so
# `.claude-m'e'm` and `.claude-m\em` still read as the folder.
_QUOTING = re.compile(r"""["'\\]""")

# What ends a path inside one shell word: whitespace, quotes, `=` (the
# `--opt=<path>` and `FOO=<path>` forms), redirection and control operators,
# and the paren, brace and comma of substitutions, brace expansion and lists.
_PATH_BREAK = re.compile(r"""[\s=<>|&;(){},'"`\ue033\ue034]+""")

# A character that, right after the store root inside a longer text, would
# continue its last folder name (`recall2` is not `recall`). Anything else
# there (the end, a separator, a quote, an operator, a glob or brace
# character, `:` or `=`) ends the name, so the text names the store.
_ROOT_CONTINUES = re.compile(r"""[^\s/\\'"`;|&<>(){}\[\],=:*?!$]""")

# Glob characters, and the cap on how many words one brace expansion yields.
# Past the cap, or in a word longer than _BRACE_WORD_CAP, a brace group is read
# as a `*` standing for whatever it expands to: a wider match, never a
# narrower one, and a bounded cost.
# A `*` bash does not glob where it stands, put in its place in the text the records rule matches (_star_marks): one
# in quotes, in a comment or in a heredoc body that no shell runs, which a program may read as its own glob, one a
# backslash escapes, which bash reads as a literal `*`, and one bash hands to git, which git globs as its pathspecs
# read a `*`. Each is one character, as the `*` is, so a marked text keeps the positions of the text it marks. A
# program's `*` reads as bash's does (_glob_part), but a program's `**` crosses no folder led by a dot
# (_reaches_through_stars); a literal `*` is no glob; git's `*` crosses `/` and every folder led by a dot, but for a
# folder named `.git` where nothing in the command moves git's work tree or repository (_GIT_STAR), and that one too
# where something does (_GIT_STAR_MOVED).
_PROGRAM_STAR = "\ue02a"
_LITERAL_STAR = "\ue02b"
_GIT_STAR = "\ue02c"
_GIT_STAR_MOVED = "\ue02d"
# A brace bash expands no group with, put in its place the same way (_star_marks): one in quotes, after a backslash,
# or in a heredoc body under a quoted delimiter that no shell runs. A brace expansion (_brace_variants) still expands
# it within the caps, as the program it reaches may (rg's `-g` does), but past the caps reads it as written, not as a
# `*`, so a long quoted text holding `{name}` reaches no kept folder; a shell the text is handed to reads it again
# with its braces (_unmarked), as it expands them.
_LITERAL_OPEN = "\ue03b"
_LITERAL_CLOSE = "\ue03d"
_BRACE_UNMARK = str.maketrans({_LITERAL_OPEN: "{", _LITERAL_CLOSE: "}"})
_GLOB_CHARS = re.compile(r"[*?\[\ue02a\ue02c\ue02d]")
_BRACE_LIMIT = 64
_BRACE_STEPS = 256
_BRACE_WORD_CAP = 1024
_BRACE_SEQUENCE = re.compile(r"^([-+]?\d+|[A-Za-z])\.\.([-+]?\d+|[A-Za-z])(?:\.\.([-+]?\d+))?$")

# The scripts the exemption admits, under <skill-root>/scripts/.
_RECALL_SCRIPTS = ("mem_recall.py", "mem_observation.py")

# The leading command of an exempt segment is `uv run` or python, matched on
# the bare word: an interpreter given by path (`./python`) is not exempt. The
# one exception is the recorded start path on a pinned repository, followed
# by `-I -S -B`: the kernel start form (_exempt_operand).
_EXEMPT_PYTHON = re.compile(r"^python(?:3(?:\.\d+)?)?$")

# Any of these anywhere in a segment refuses the exemption. Every redirection
# form (`>`, `>>`, `<`, `2>`, `&>`, `>|`, `&>>`, `<<<`, `>&2`, and `<(...)` and
# `>(...)`) carries a `<` or a `>`; command substitution is `$(` or a backtick.
_EXEMPT_REFUSED = ("<", ">", "`", "$(")

# A leading assignment that changes which interpreter, which modules, which
# libraries, which configuration or which home folder the exempt call would
# use refuses the exemption.
_EXEMPT_UNSAFE_ASSIGNMENT = re.compile(
    r"^[({]*(?:PATH|VIRTUAL_ENV|CONDA_\w*|PYTHON\w*|UV_\w*|LD_\w*|DYLD_\w*"
    r"|HOME|USERPROFILE|APPDATA|LOCALAPPDATA|XDG_\w*|GIT_\w*)="
)

# A directory change anywhere in the command moves where a relative script
# path lands when the command runs, so it refuses a relative operand.
_CHDIR = re.compile(r"""(?:^|[\s;&|(){}'"`])(?:cd|pushd|popd)(?=$|[\s;&|(){}'"`])""")

# What can change, for the rest of a command, what a later `uv` or `python`
# resolves to or the environment it runs with: these builtins at the head of
# any segment, these keywords ahead of it (a loop or coprocess variable, a
# function), a segment of assignments only (`PATH=/x; ...`), a function
# definition, `printf -v`, and arithmetic or a `${VAR:=...}` default, which
# assign as well. Any one of them refuses the exemption to every segment of
# that command; the leading assignments of an exempt segment itself are
# checked against _EXEMPT_UNSAFE_ASSIGNMENT instead.
_REBINDING_WORDS = frozenset(
    {
        ".",
        "source",
        "export",
        "declare",
        "typeset",
        "readonly",
        "local",
        "unset",
        "alias",
        "hash",
        "enable",
        "eval",
        "shopt",
        "builtin",
        "trap",
        "read",
        "mapfile",
        "readarray",
        "let",
        "getopts",
    }
)
_REBINDING_KEYWORDS = frozenset({"for", "select", "function", "coproc"})
# Words that run what follows them in this shell, so a rebinding builtin behind
# them rebinds as it does at the head (`command export PATH=...`), and so does
# an assignment behind the `time` keyword (`time PATH=...`). `command -v` and
# `-V` only look a name up and run nothing.
_CURRENT_SHELL_WRAPPERS = frozenset({"command", "time"})
# Rebinding shapes the word scan in _command_rebinds cannot reach, because it
# splits a command at blanks and reads only each segment's head. Each changes
# command lookup or the environment where a bare `NAME=` head does not sit:
#   - `((` and `$[` open arithmetic (a `$((` holds `((`), which can assign;
#   - the hash and alias arrays rebind a command name by entry. Any mention of
#     them counts, even one that only reads them (`${#BASH_CMDS[@]}`, a search
#     for the word): a command whose name the text does not spell can write an
#     entry (`"$(printf %s r e a d)" 'BASH_CMDS[cat]' <<< /bin/rm` runs `read`),
#     and then the array's name is all the text shows of the write.
_REBINDING_TEXT = re.compile(r"\(\(|\$\[|(?<![A-Za-z0-9_])BASH_(?:CMDS|ALIASES)(?![A-Za-z0-9_])")
# A subscript may nest (`PATH[a[0]]=x`), and bash reads one with blanks in it
# (`PATH[ 0 ]=x`) as a single assignment word, which shlex splits at the blanks:
# _command_rebinds also matches a head that opens a subscript against the
# segment's words joined again.
_ANY_ASSIGNMENT = re.compile(r"^[({]*[A-Za-z_][A-Za-z0-9_]*(?:\[.*\])?\+?=")
_OPEN_SUBSCRIPT_HEAD = re.compile(r"^[({]*[A-Za-z_][A-Za-z0-9_]*\[")

# A mutation: a `=` that is not a comparison (`==`, `!=`, `<=`, `>=`, `=~`), a
# compound assignment (`+= -= *= /= %= &= ^= |= <<= >>=`), or `++`/`--`. Where
# bash evaluates arithmetic, it assigns.
_MUTATION = r"(?:(?<![=!<>])=(?![=~])|\+=|-=|\*=|/=|%=|\^=|\|=|&=|<<=|>>=|\+\+|--)"
# A mutation in arithmetic: after a name or a subscript's `]`, blanks allowed
# between (`PATH = 1`, `BASH_CMDS[cat]++`), or a `++`/`--` before a name.
_ARITHMETIC_MUTATION = re.compile(
    rf"(?:(?<![A-Za-z0-9_])[A-Za-z_][A-Za-z0-9_]*|\])[ \t]*(?P<op>{_MUTATION})"
    r"|(?P<pre>\+\+|--)[ \t]*[A-Za-z_]"
)
# A mutation glued to a name or a subscript's `]`, the only kind read in a
# `[[ ]]` test: there a lone `=` compares strings, and `--help` is a word.
_GLUED_MUTATION = re.compile(rf"(?:(?<![A-Za-z0-9_])[A-Za-z_][A-Za-z0-9_]*|\])(?P<op>{_MUTATION})")

# Where bash evaluates arithmetic outside `((` and `$[`, so a mutation there
# assigns (_arithmetic_rebinds):
#   - the offset and length of a `${...}` substring (`${PWD:PATH=1}`);
#   - a subscript inside a `${...}` (`${a[PATH=1]}`, `${a[BASH_CMDS[cat]++]}`),
#     in a word that assigns to it (`a[PATH=1]=x`), and in a name that `-v` or
#     `-R` reads in a `test`, `[` or `[[` (`test -v 'a[PATH=1]'`);
#   - a `[[ ]]` test that compares numbers (`-eq`, `-ne`, `-lt`, `-le`, `-gt`,
#     `-ge`), whose operands are arithmetic (`[[ 1 -eq PATH=1 ]]`), with the
#     subscripts inside it.
# A bracket anywhere else is no subscript bash evaluates (`grep 'a[b=c]'` hands
# grep a character class), so a mutation in it does not count. A `${...}` also
# assigns by its operator: a `=` or `:=` right after the name and any subscript
# (`${x=1}`, `${x:=1}`, `${BASH_CMDS[cat]:=/bin/rm}`, `${!x:=1}`); a `=` later in
# it (`${PWD#*=}`, `${line%=*}`, `${x:-a=b}`, `${x/=/-}`) is only text. Brackets
# and braces are paired quote-blind in one pass and every span is found from
# them, so the reading stays linear in the command's length. This scan reads
# the raw text, so a word spelled with quotes (`[[ "PATH"=1 -eq 1 ]]`,
# `test -v 'a["PATH"=1]'`) escapes it: the lexer's reading counts those
# (_lexed_rebinds, _lexed_command_rebinds and _lex_brace). In order below: a
# `${` with its `!` or `#` and its parameter, a `NAME[` that opens a subscript,
# `[[` and `]]` where they stand as words, `test` or `[` as a word, a `-v` or
# `-R` operand, and the text between two of `;`, `&`, `|` and a newline.
_PARAMETER =re.compile(r"\$\{([!#]?)([A-Za-z_][A-Za-z0-9_]*|[0-9]+|[@*#?$!-])")
_SUBSCRIPT = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z_][A-Za-z0-9_]*\[")
_TEST_BOUND = re.compile(r"(?<![^\s;&|(){}!])\[\[(?=\s)|(?<=\s)\]\](?![^\s;&|()])")
_TEST_COMMAND = re.compile(r"""(?<![^\s;&|(){}!'"])(?:test|\[)(?=[\s'"])""")
_NAME_OPERAND = re.compile(r"""(?<![^\s!('"])-[vR](?=[\s'"])""")
_ARITH_COMPARISON = re.compile(r"(?<![A-Za-z0-9_])-(?:eq|ne|lt|le|gt|ge)(?![A-Za-z0-9_])")
_SIMPLE_PIECE = re.compile(r"[^;&|\n]+")
# An assignment whose value OPENS a command substitution, for a name that
# changes command lookup or the interpreter (the names _EXEMPT_UNSAFE_ASSIGNMENT
# lists). shlex splits the substitution at its blanks, so _strip_leading_noise
# would eat `PATH=$(printf` and read the rest as a command; this keeps the whole
# assignment a rebinding (`PATH=$(printf %s /x):$PATH`). The opener must sit
# right after the `=`, so a markdown code span such as `` `PYTHON_COLORS=0` ``
# in a heredoc body is not read as one.
_VALUE_SUBSTITUTION = re.compile(
    r"(?:^|[\s;&|(){}])(?:PATH|VIRTUAL_ENV|CONDA_\w*|PYTHON\w*|UV_\w*|LD_\w*"
    r"|DYLD_\w*|HOME|USERPROFILE|APPDATA|LOCALAPPDATA|XDG_\w*|GIT_\w*)"
    r"(?:\[[^][]*\])?\+?=(?:\$\(|`)"
)


def _closers(text: str, opener: str, closer: str) -> dict[int, int]:
    """Where each `opener` in the text closes, paired quote-blind the way
    nested brackets pair; one that never closes runs to the text's end."""
    closes: dict[int, int] = {}
    unclosed: list[int] = []
    for match in re.finditer(f"[{re.escape(opener)}{re.escape(closer)}]", text):
        if match.group() == opener:
            unclosed.append(match.start())
        elif unclosed:
            closes[unclosed.pop()] = match.start()
    for index in unclosed:
        closes[index] = len(text)
    return closes


def _mutation_within(command: str, pattern: re.Pattern[str], spans: list[tuple[int, int]]) -> bool:
    """True when a mutation `pattern` finds has its operator inside one of the
    (start, end) spans."""
    if not spans:
        return False
    starts: list[int] = []
    ends: list[int] = []
    for start, end in sorted(spans):
        if starts and start <= ends[-1]:
            ends[-1] = max(ends[-1], end)
        else:
            starts.append(start)
            ends.append(end)
    for match in pattern.finditer(command):
        at = match.start("op") if match.group("op") is not None else match.start("pre")
        index = bisect.bisect_right(starts, at) - 1
        if index >= 0 and at < ends[index]:
            return True
    return False


def _arithmetic_rebinds(command: str) -> bool:
    """True when a `${...}` assigns by its operator, or a mutation stands where
    bash evaluates arithmetic outside `((` and `$[` (see the comment above)."""
    brackets = _closers(command, "[", "]") if "[" in command else {}
    braces: dict[int, int] | None = None
    spaced: list[tuple[int, int]] = []  # blanks may stand around the operator
    glued: list[tuple[int, int]] = []  # `[[ ]]` number tests: glued to a name

    def subscripts(start: int, end: int) -> None:
        for match in _SUBSCRIPT.finditer(command, start, end):
            spaced.append((match.end(), brackets[match.end() - 1]))

    for match in _PARAMETER.finditer(command):
        after = match.end()
        if command.startswith("[", after):
            spaced.append((after + 1, brackets[after]))
            after = brackets[after] + 1
        if command.startswith(("=", ":="), after):
            return True
        if command.startswith(":", after) and command[after + 1 : after + 2] not in ("-", "=", "+", "?"):
            if braces is None:
                braces = _closers(command, "{", "}")
            spaced.append((after + 1, braces[match.start() + 1]))
    for match in _SUBSCRIPT.finditer(command):
        close = brackets[match.end() - 1]
        if command.startswith(("=", "+="), close + 1):
            spaced.append((match.end(), close))
    tests: list[tuple[int, int]] = []
    opened: int | None = None
    for match in _TEST_BOUND.finditer(command):
        if match.group() == "[[":
            if opened is None:
                opened = match.end()
        elif opened is not None:
            tests.append((opened, match.start()))
            opened = None
    if opened is not None:
        tests.append((opened, len(command)))
    for start, end in tests:
        numbers = _ARITH_COMPARISON.search(command, start, end) is not None
        if numbers:
            glued.append((start, end))
        if numbers or _NAME_OPERAND.search(command, start, end):
            subscripts(start, end)
    for piece in _SIMPLE_PIECE.finditer(command):
        start, end = piece.span()
        if _TEST_COMMAND.search(command, start, end) and _NAME_OPERAND.search(command, start, end):
            subscripts(start, end)
    return _mutation_within(command, _ARITHMETIC_MUTATION, spaced) or _mutation_within(
        command, _GLUED_MUTATION, glued
    )


def _rebinding_text(command: str) -> bool:
    """The rebinding shapes the per-segment word scan in _command_rebinds
    cannot reach (see _REBINDING_TEXT): `((` or `$[`, any mention of the hash
    or alias arrays, a `${...}` that assigns or a mutation where bash evaluates
    arithmetic (_arithmetic_rebinds), and an assignment whose value opens a
    substitution. Read quote-blind, like the word scan and the separator
    split, and in time linear in the command's length."""
    if _REBINDING_TEXT.search(command) or _VALUE_SUBSTITUTION.search(command):
        return True
    return _arithmetic_rebinds(command)


# How much of a denied segment its deny reason quotes.
_SEGMENT_SHOWN = 160

# macOS file systems ignore case and Unicode normalization by default, so on
# macOS the deny side compares paths NFC-normalized and casefolded.
_FOLD_CASE_AND_FORM = sys.platform == "darwin"


def _scripts_dir() -> str:
    """<skill-root>/scripts, from this file's own path (scripts/hooks/<this>)."""
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _pinned_paths() -> list[str]:
    """The two recall scripts the exemption admits, as absolute paths.

    The skill root comes from this file's location, not from an env var: the
    guard ships in <skill-root>/scripts/hooks/ beside the scripts it pins, its
    own path cannot be absent or set by a tool call, and an env var would mean
    a new value on the hook command that preflight writes, which an older
    arming lacks. Both the path this file runs from and its symlink-resolved
    form count, so a skill reached through a symlinked folder still matches.
    """
    here = os.path.abspath(__file__)
    pinned: list[str] = []
    for hook in (here, os.path.realpath(here)):
        scripts = os.path.dirname(os.path.dirname(hook))
        for name in _RECALL_SCRIPTS:
            path = os.path.join(scripts, name)
            if path not in pinned:
                pinned.append(path)
    return pinned


def _pinned_scripts() -> frozenset[str]:
    """The pinned paths as written, folded by os.path.normcase only."""
    return frozenset(os.path.normcase(path) for path in _pinned_paths())


def _pinned_real_scripts() -> frozenset[str]:
    """The files the pinned paths lead to, symlinks resolved, normcased."""
    return frozenset(os.path.normcase(_real(path)) for path in _pinned_paths())


def _home_dirs() -> list[str]:
    """Every home folder a spelling can mean: HOME, USERPROFILE and `~`."""
    homes: list[str] = []
    for value in (
        os.environ.get("HOME"),
        os.environ.get("USERPROFILE"),
        os.path.expanduser("~"),
    ):
        if value and not value.startswith("~") and value not in homes:
            homes.append(value)
    return homes


def _fold(path: str) -> str:
    """A path or text as the deny side compares it.

    os.path.normcase (case and separators on Windows), and on macOS, whose
    file systems ignore case and Unicode normalization by default, NFC and
    casefolded too. Never used to grant the exemption, where a wider match
    would let another file through.
    """
    folded = os.path.normcase(path)
    if _FOLD_CASE_AND_FORM:
        folded = unicodedata.normalize("NFC", folded).casefold()
    return folded


# No system looks up a path longer than this (Linux takes 4096 bytes, macOS
# 1024, Windows 32767 UTF-16 units). os.path.realpath walks a path one name at
# a time and hands the system the whole path resolved so far at each step,
# which costs time in the square of its length: one Bash word of a few MB
# spelled as a path (`a/a/a/...`) kept the guard past Claude Code's 600 s hook
# timeout while a run latch is present. A longer word can still name a file,
# though: the shell reads a glob of 33,000 `*` as the short name it matches,
# and `mkdir -p` walks a path a folder at a time. So _real_long still resolves
# it, in stretches no longer than this.
_MAX_RESOLVED = 32_768

# The most names _real_long hands realpath for one path: twice as many as
# realpath looks up for the names of a path within _MAX_RESOLVED, which holds
# at most half as many names as it has characters, since a name and its
# separator take two. Each realpath call on a stretch looks up every name of
# the path it is handed, the path resolved so far again and then the stretch,
# and each lookup hands the system the whole path up to that name. A link to
# `.` keeps the resolved path short however often it repeats, and as deep as
# the system looks up (on Linux some 2,000 folders, each walked again by every
# lookup), so the time a run of them took grew with its length at about 70 s
# a MB, and a word of a few MB could outlast the hook's timeout. A path whose
# names would come to more than this is refused, unresolved (_TooManyLookups).
# The count leaves out the names inside the targets of the links realpath
# follows (some 2,000 in a target on Linux, looked up again by each stretch)
# and covers one path, not a call: the module docstring states that residual.
_MAX_LONG_LOOKUPS = _MAX_RESOLVED


class _TooManyLookups(Exception):
    """A path longer than _MAX_RESOLVED whose links keep it short, so that
    its names, counted again for each stretch, come to more than
    _MAX_LONG_LOOKUPS lookups. Nothing catches it short of _mem_gate, which
    runs the checks that resolve paths only while a run latch is present, and
    refuses the call (failing closed)."""


@functools.lru_cache(maxsize=None)
def _real(path: str) -> str:
    """os.path.realpath, memoized; the path unchanged when it cannot resolve.
    A path longer than _MAX_RESOLVED gets realpath's answer from _real_long,
    in time linear in its length, or raises _TooManyLookups."""
    try:
        if len(path) > _MAX_RESOLVED:
            return _real_long(path)
        return os.path.realpath(path)
    except (OSError, ValueError, RuntimeError):
        return path


def _real_long(path: str) -> str:
    """os.path.realpath of a path longer than _MAX_RESOLVED, from realpath
    calls on stretches of it no longer than the bound.

    realpath looks up the path resolved so far with the next name joined to
    it, follows a symlink it finds there, and keeps a name it cannot look up
    as written. So resolving the path a stretch of whole names at a time,
    with the path resolved so far in front, gives realpath's answer; and once
    that path joined to the next name is longer than the bound, no lookup of
    it or of any longer path succeeds, and the rest is kept as written. It is
    the path resolved so far that is measured, not the path as written: a
    link to `.` keeps the resolved path short however often it repeats, and
    realpath follows a link after it. Rather than hand realpath more than
    _MAX_LONG_LOOKUPS names in all, counting the names of the path resolved
    so far that each stretch looks up again, it raises _TooManyLookups. The
    names inside the targets of the links realpath follows are not counted
    (the module docstring states that residual).

    Before Python 3.13, realpath stops at a symlink loop and keeps the rest of
    the path as written, and abspath then applies any `..` the targets met on
    the way left in it, which can take the loop out of the path and leave a
    link after it unresolved. So when a stretch stops at a loop, every later
    name is kept as written too (_realpath_stretch says when it does), rather
    than handed to the next stretch, which would follow that link.

    From Python 3.13 realpath goes on past a loop, keeping the loop's link in
    the path, and within one call reuses what each link it met resolved to,
    a loop's links included; a stretch looks such a link up afresh. So from
    3.13, and only for a path through a symlink loop, the answer can differ
    from realpath's: with lm -> ln/C and ln -> lm, a path through lm that
    goes on past a stretch's end comes back with C twice. The system refuses
    any path through a loop (ELOOP), so a call reaches nothing through such
    a path either way.

    Windows looks a path up whole, never one longer than a written path can
    be, so there the first stretch is resolved and the rest kept: that finds
    every link realpath on the whole path could. A path with a `..` step,
    which realpath applies to the path resolved so far, goes to realpath
    whole: the deny side (_abs_forms, _roots) hands only abspath's output,
    which has none, and _is_pinned never hands a long path.
    """
    sep = os.sep
    drive, rest = os.path.splitdrive(path)
    names = rest.split(sep)
    if not os.path.isabs(path) or os.pardir in names:
        return os.path.realpath(path)
    names = [name for name in names if name and name != os.curdir]
    resolved = drive + sep
    done = lookups = 0
    while done < len(names):
        size, end = len(resolved), done
        while end < len(names) and size + len(sep) + len(names[end]) <= _MAX_RESOLVED:
            size += len(sep) + len(names[end])
            end += 1
        if end == done:
            break
        lookups += resolved.count(sep) + end - done
        if lookups > _MAX_LONG_LOOKUPS:
            raise _TooManyLookups(f"{lookups:,} lookups for a {len(path):,}-character path")
        resolved, whole = _realpath_stretch(_joined(resolved, names[done:end]))
        done = end
        if os.name == "nt" or not whole:
            break
    return _joined(resolved, names[done:])


def _realpath_stretch(path: str) -> tuple[str, bool]:
    """os.path.realpath(path), with False when realpath stopped at a symlink
    loop and kept the rest as written, which it does before Python 3.13.

    There realpath returns abspath of what posixpath._joinrealpath returns,
    whose second value is False after a loop. That helper is private, so it
    is called only on the versions that have it, with the arguments realpath
    hands it, and should a release take other arguments, realpath's own
    answer is returned. From 3.13, and on Windows, the answer is realpath's,
    with True.
    """
    join_real = getattr(os.path, "_joinrealpath", None) if sys.version_info < (3, 13) else None
    if join_real is None:
        return os.path.realpath(path), True
    try:
        resolved, whole = join_real(path[:0], path, False, {})
    except TypeError:  # a release whose helper takes other arguments
        return os.path.realpath(path), True
    return os.path.abspath(resolved), bool(whole)


def _joined(head: str, names: list[str]) -> str:
    """The names joined under head, by the separator alone (os.path.join
    would read a name holding a drive as a new start)."""
    if not names:
        return head
    sep = os.sep
    return (head if head.endswith(sep) else head + sep) + sep.join(names)


def _roots(path: str) -> tuple[str, ...]:
    """A folder as written and with its symlinks resolved, both folded."""
    try:
        absolute = os.path.abspath(path)
    except (TypeError, ValueError):
        return (_fold(path),)
    forms = (_fold(absolute), _fold(_real(absolute)))
    return forms if forms[0] != forms[1] else forms[:1]


def _claude_mem_roots(homes: list[str]) -> tuple[str, ...]:
    """claude-mem's own folder under each home, written and resolved, folded."""
    roots: list[str] = []
    for home in homes:
        for root in _roots(os.path.join(home, ".claude-mem")):
            if root not in roots:
                roots.append(root)
    return tuple(roots)


def _ansi_c_char(match: re.Match) -> str:
    body = match.group(1)
    try:
        if body[0] in "xuU" and len(body) > 1:
            return chr(int(body[1:], 16))
        if body[0] in "01234567":
            return chr(int(body, 8) & 0xFF)
    except (ValueError, OverflowError):
        return ""
    if body[0] == "c" and len(body) == 2:
        return chr(ord(body[1]) & 0x1F)
    if body in _ANSI_C_SIMPLE:
        return _ANSI_C_SIMPLE[body]
    # `\\`, `\'`, `\"` and `\?` stand for the character; bash keeps any other escape as written, backslash and all.
    return body if body in ("\\", "'", '"', "?") else "\\" + body


def _ansi_c_text(body: str) -> str:
    """The text bash reads the body of a $'...' as: its escapes decoded, an escape bash does not know kept as written,
    and, as in bash, ending at its first NUL (`\\0`, `\\x00`, `\\c@` and the other spellings of it): the text after
    it inside the quotes is dropped."""
    return _ANSI_C_ESCAPE.sub(_ansi_c_char, body).split("\0", 1)[0]


def _decode_ansi_c(text: str) -> str:
    """Each $'...' word the regular expression finds decoded (_ansi_c_text) and quoted again, so shlex reads it as one
    word: a wider reading than the lexer's, for a text _bash_lex does not read (_quote_readings)."""
    return _ANSI_C.sub(lambda match: shlex.quote(_ansi_c_text(match.group(1))), text)


# Bash's locale quoting, $"...": outside a locale with a message catalogue for
# the text, the text as a double-quoted word. A `$"` is read as a `"` as well.
_LOCALE_QUOTE = re.compile(r'\$"')


@functools.lru_cache(maxsize=1024)
def _quote_readings(text: str) -> tuple[str, ...]:
    """The text as written, then read with each $'...' word decoded (_ansi_c_text), then with each `$"` read as `"`,
    in every combination. Where _bash_lex reads the text exactly, at the quotes it finds there (_lexed_quotes); where
    it does not (a piece of a command cut inside a quote, or a construct it does not model), at every `$'...'` and
    `$"` the regular expressions find (_decode_ansi_c, _LOCALE_QUOTE), a wider reading."""
    out = [text]
    if "$'" not in text and '$"' not in text:
        return (text,)
    quotes = _lexed_quotes(text)
    if quotes is None:
        if "$'" in text:
            out.append(_decode_ansi_c(text))
        if '$"' in text:
            out.extend([_LOCALE_QUOTE.sub('"', reading) for reading in out])
        return tuple(dict.fromkeys(out))

    def read(kinds: tuple[str, ...]) -> str:
        pieces: list[str] = []
        index = 0
        for start, end, kind in quotes:
            if kind not in kinds:
                continue
            pieces.append(text[index:start])
            pieces.append(shlex.quote(_ansi_c_text(text[start + 2 : end - 1])) if kind == "ansi-c" else "")
            index = end
        pieces.append(text[index:])
        return "".join(pieces)

    out += [read(("ansi-c",)), read(("locale",)), read(("ansi-c", "locale"))]
    return tuple(dict.fromkeys(out))


def _mentions_claude_mem(value: str) -> bool:
    """True when `.claude-mem` sits anywhere in the value, read with its quotes
    and backslashes taken out and its $'...' words decoded."""
    target = _fold(".claude-mem")
    texts = _quote_readings(value)
    return any(target in _fold(_QUOTING.sub("", text)) for text in texts)


def _spellings(text: str, homes: list[str], cwd: str) -> list[str]:
    """The text as written, plus copies with each extglob group read as a `*`,
    with $PWD (or `$(pwd)`) read as the cwd, and with each home variable
    spelling read as each home folder, in every combination."""
    out = [text]
    if _EXTGLOB.search(text):
        out.append(_EXTGLOB.sub("*", text))
    if _PWD_VAR.search(text):
        out.extend([_PWD_VAR.sub(lambda _match: cwd, variant) for variant in list(out)])
    if _HOME_VAR.search(text):
        for variant in list(out):
            for home in homes:
                out.append(_HOME_VAR.sub(lambda _match, home=home: home, variant))
    return out


def _sequence_width(end: str) -> int:
    """The width bash pads a numeric sequence to for one of its ends: the end's
    length where it has a leading zero (`05`, `-05`), else none."""
    digits = end.lstrip("-+")
    return len(end) if end[:1] != "+" and len(digits) > 1 and digits[0] == "0" else 0


def _brace_sequence(body: str) -> list[str] | None:
    """The words of a `{a..b}` or `{a..b..step}` sequence, or None. As in bash,
    each end and the step may carry a sign, the step's is ignored, and an end
    with a leading zero pads every number to the wider end's length."""
    match = _BRACE_SEQUENCE.match(body)
    if not match:
        return None
    first, last, step_text = match.groups()
    step = abs(int(step_text)) if step_text else 1
    step = step or 1
    numeric = [part.lstrip("-+").isdigit() for part in (first, last)]
    if all(numeric):
        start, end = int(first), int(last)
        width = max(_sequence_width(first), _sequence_width(last))

        def to_text(number: int) -> str:
            return f"{number:0{width}d}"
    elif not any(numeric):
        start, end = ord(first), ord(last)
        to_text = chr
    else:
        return None
    count = abs(end - start) // step + 1
    if count > _BRACE_LIMIT:
        return ["*"]
    direction = 1 if end >= start else -1
    return [to_text(start + direction * step * index) for index in range(count)]


def _brace_group(word: str) -> tuple[int, int, list[str]] | None:
    """The leftmost brace expansion in a word: (open, close, alternatives).

    A group is a `{...}` holding a comma of its own, or a `{a..b}` sequence;
    other braces are literal, as in bash. Quoting is not tracked, so a quoted
    group expands too: a wider match, never a narrower one. One pass.
    """
    stack: list[tuple[int, list[int]]] = []
    best: tuple[int, int, list[str]] | None = None
    for pos, char in enumerate(word):
        if char == "{":
            stack.append((pos, []))
        elif char == "," and stack:
            stack[-1][1].append(pos)
        elif char == "}" and stack:
            start, commas = stack.pop()
            if best is not None and best[0] < start:
                continue
            if commas:
                edges = [start, *commas, pos]
                alternatives = [word[a + 1 : b] for a, b in zip(edges, edges[1:])]
            else:
                alternatives = _brace_sequence(word[start + 1 : pos])
            if alternatives is not None:
                best = (start, pos, alternatives)
    return best


def _brace_flatten(word: str) -> str:
    """Every outermost brace group as one `*`, in one pass."""
    closes: dict[int, int] = {}
    stack: list[int] = []
    for pos, char in enumerate(word):
        if char == "{":
            stack.append(pos)
        elif char == "}" and stack:
            closes[stack.pop()] = pos
    out: list[str] = []
    pos = 0
    while pos < len(word):
        end = closes.get(pos)
        if end is None:
            out.append(word[pos])
            pos += 1
        else:
            out.append("*")
            pos = end + 1
    return "".join(out)


def _brace_variants(word: str) -> list[str]:
    """Every word a brace expansion of `word` yields, within the caps, a brace marked as one bash expands no group
    with (_LITERAL_OPEN, _LITERAL_CLOSE) expanded too, since the program it reaches may expand it; past the caps, the
    word with each group of unmarked braces read as a `*` (_brace_flatten) and each marked one kept as written."""
    marked = _LITERAL_OPEN in word or _LITERAL_CLOSE in word
    plain = word.translate(_BRACE_UNMARK) if marked else word
    if "{" not in plain or "}" not in plain:
        return [word]
    if len(word) > _BRACE_WORD_CAP:
        return [_brace_flatten(word).translate(_BRACE_UNMARK)]
    done: list[str] = []
    pending = [plain]
    steps = 0
    while pending:
        current = pending.pop()
        group = _brace_group(current)
        if group is None:
            done.append(current)
            continue
        steps += 1
        start, end, alternatives = group
        if steps > _BRACE_STEPS or len(done) + len(pending) + len(alternatives) > _BRACE_LIMIT:
            if marked:
                return [*done, _brace_flatten(word).translate(_BRACE_UNMARK)]
            done.append(_brace_flatten(current))
            continue
        pending.extend(current[:start] + alt + current[end + 1 :] for alt in alternatives)
    return done


def _holds_root(folded: str, root: str) -> bool:
    """True when a root sits anywhere in the (folded) text and its last folder
    name ends there: the `-o<store>`, `@<store>`, `file://<store>`,
    `host:<store>`, `//<store>` and `/proc/self/root<store>` forms."""
    if root.endswith(os.sep):  # a file-system root
        return root in folded
    start = folded.find(root)
    while start != -1:
        end = start + len(root)
        if end == len(folded) or not _ROOT_CONTINUES.match(folded[end]):
            return True
        start = folded.find(root, start + 1)
    return False


def _components(path: str) -> list[str]:
    return [part for part in path.split(os.sep) if part]


# The POSIX character classes a bracket expression names, `[[:digit:]]` and the
# others, by their ASCII members. Outside ASCII a class's members follow the
# locale, so a class is read as holding every character past ASCII too, and a
# negated bracket expression as matching them all: a wider match, never a
# narrower one.
_GLOB_CLASSES = {
    "alnum": "0-9A-Za-z",
    "alpha": "A-Za-z",
    "ascii": "\\x00-\\x7f",
    "blank": " \\t",
    "cntrl": "\\x00-\\x1f\\x7f",
    "digit": "0-9",
    "graph": "!-~",
    "lower": "a-z",
    "print": " -~",
    "punct": "!-/:-@\\[-`{-~",
    "space": "\\t-\\r ",
    "upper": "A-Z",
    "word": "0-9A-Za-z_",
    "xdigit": "0-9A-Fa-f",
}


def _bracket(part: str, index: int) -> tuple[str, int] | None:
    """The bracket expression opening at part[index] as a regular expression,
    read as bash reads it, and the index past it; None where no `]` closes it,
    so its `[` is a plain character. `!` or `^` first negates it, a `]` first
    is a member, `[:class:]`, `[=c=]` and `[.c.]` name members, a backslash
    escapes the character after it, and `a-z` is a range."""
    size = len(part)
    pos = index + 1
    negated = pos < size and part[pos] in "!^"
    if negated:
        pos += 1
    members: list[str] = []
    wide = False
    first = True
    while pos < size:
        char = part[pos]
        if char == "]" and not first:
            body = "".join(members) + ("\\x80-\\U0010ffff" if wide and not negated else "")
            if not body:
                return None
            return f"[{'^' if negated else ''}{body}]", pos + 1
        first = False
        if char == "[" and part[pos + 1 : pos + 2] in (":", "=", "."):
            kind = part[pos + 1]
            close = part.find(kind + "]", pos + 2)
            if close != -1:
                name = part[pos + 2 : close]
                if kind == ":":
                    members.append(_GLOB_CLASSES.get(name, "\\x00-\\U0010ffff"))
                    wide = True
                else:
                    members.extend(re.escape(c) for c in name)
                pos = close + 2
                continue
        if char == "\\" and pos + 1 < size:
            pos += 1
            char = part[pos]
        if part[pos + 1 : pos + 2] == "-" and pos + 2 < size and part[pos + 2] != "]":
            last = part[pos + 2]
            members.append(f"{re.escape(char)}-{re.escape(last)}" if char <= last else re.escape(char))
            pos += 3
            continue
        members.append(re.escape(char))
        pos += 1
    return None


@functools.lru_cache(maxsize=4096)
def _glob_part(part: str) -> re.Pattern[str]:
    """One name's glob as a regular expression, read as bash reads it: `*` any
    run of characters, `?` any one, a bracket expression as _bracket reads it,
    a backslash escaping the character after it. Each matches a name led by a
    dot too, as bash does with `dotglob` set: a wider match, never a narrower
    one."""
    out: list[str] = []
    index, size = 0, len(part)
    while index < size:
        char = part[index]
        if char in ("*", _PROGRAM_STAR, _GIT_STAR, _GIT_STAR_MOVED):
            out.append(".*")
        elif char == "?":
            out.append(".")
        elif char == "[" and (bracket := _bracket(part, index)) is not None:
            out.append(bracket[0])
            index = bracket[1]
            continue
        elif char == "\\" and index + 1 < size:
            index += 1
            out.append(re.escape(part[index]))
        else:
            out.append(re.escape(char))
        index += 1
    return re.compile("".join(out), re.DOTALL)


def _glob_matches_name(name: str, part: str) -> bool:
    """Whether one name's glob (_glob_part) matches the name."""
    return _glob_part(part).fullmatch(name) is not None


def _globstar(part: str) -> str | None:
    """What a glob's part is as a `**`: "bash" for one bash globs (both stars bash's own, or one of them), "program"
    for one bash does not glob (_PROGRAM_STAR twice), None for any other part."""
    if len(part) != 2 or not set(part) <= {"*", _PROGRAM_STAR}:
        return None
    return "bash" if "*" in part else "program"


def _git_moves(part: str, progress: int, name: str) -> list[int | None]:
    """Where one name takes a glob's part that holds a `*` git globs (_GIT_STAR, _GIT_STAR_MOVED), read as git's
    pathspecs read it, a `*` that crosses `/`: the part is the text between those stars, each read as _glob_part
    reads a name's glob, and `progress` says how far the names before this one took it, 0 at its start and `n` inside
    its `n`th such star. None in the list where the name ends the part, `n` where the name ends inside its `n`th
    star. A name `.git` the part never takes where nothing moves git's work tree (_GIT_STAR only): git's own walk
    skips every folder of that name."""
    if _GIT_STAR_MOVED not in part and name == ".git":
        return []
    pieces = [_glob_part(piece).pattern for piece in re.split(f"[{_GIT_STAR}{_GIT_STAR_MOVED}]", part)]
    lead = ".*" if progress else ""
    moves: list[int | None] = []
    if re.fullmatch(lead + ".*".join(pieces[progress:]), name, re.DOTALL):
        moves.append(None)
    for inside in range(max(progress, 1), len(pieces)):
        if re.fullmatch(lead + "".join(piece + ".*" for piece in pieces[progress:inside]) + ("" if inside > progress else ".*"), name, re.DOTALL):
            moves.append(inside)
    return moves


def _reaches_through_stars(pattern: list[str], names: list[str]) -> bool:
    """Whether the glob's parts can match the root's names whole, a `**` part
    matching any run of names. A `**` bash globs matches as bash's `globstar`
    reads it, those led by a dot too: `dotglob` can be on where the command
    does not show it (a shell profile, a spelling of `shopt` the guard does
    not read), so such a `**` counts as crossing a folder led by a dot in
    every command. A `**` that counts as a program's own (_globstar, on the
    closed list of _star_marks) reaches what such a program's default `**`
    reaches: a run of names none of them led by a dot. A part that holds a
    `*` git globs takes a run of names as git's pathspecs do (_git_moves).
    Its parts past the root's depth match what lies under it."""
    reached: set[tuple[int, int]] = {(0, 0)}
    for name in names:
        reach = set(reached)
        for index, progress in reached:
            while not progress and index < len(pattern) and _globstar(pattern[index]):
                index += 1
                reach.add((index, 0))
        following: set[tuple[int, int]] = set()
        for index, progress in reach:
            if index == len(pattern):
                continue
            part = pattern[index]
            if _GIT_STAR in part or _GIT_STAR_MOVED in part:
                following.update((index + 1, 0) if move is None else (index, move) for move in _git_moves(part, progress, name))
                continue
            star = _globstar(part)
            if star == "bash" or (star == "program" and not name.startswith(".")):
                following.add((index, 0))
            elif star is None and _glob_matches_name(name, part):
                following.add((index + 1, 0))
        if not following:
            return False
        reached = following
    return True


def _under(path: str, root: str, stars: int = 0) -> bool:
    """True when `path` is the root, lies under it, or is a glob that can match
    it or a path under it (both folded), each name's glob read by
    _glob_matches_name. With `stars` 0 (the store and the latch), a `**` above
    the root's depth is a search from an ancestor, the accepted residual, so
    it is not a match. With `stars` set (UCG's records), a `**` bash globs
    matches any run of names, those led by a dot too, and one bash does not
    glob (_star_marks) a run of names none led by a dot
    (_reaches_through_stars)."""
    if path == root:
        return True
    if path.startswith(root if root.endswith(os.sep) else root + os.sep):
        return True
    if not _GLOB_CHARS.search(path):
        return False
    pattern, names = _components(path), _components(root)
    if stars:
        return _reaches_through_stars(pattern, names)
    if len(pattern) < len(names):
        return False
    for part, name in zip(pattern, names):
        if part == "**" or not _glob_matches_name(name, part):
            return False
    return True


def _pathlike(piece: str) -> bool:
    """A piece of a word that reads as a path: `~`, `.` or a drive in front, or
    a separator in it. A bare word is left to the whole-word check, so a word
    of a commit message that equals a relative store name is not a path."""
    if not piece:
        return False
    if piece[0] in "~." or "/" in piece or os.sep in piece:
        return True
    return bool(os.path.splitdrive(piece)[0])


def _abs_forms(candidate: str, base: str, homes: list[str], cwd: str) -> list[str]:
    """Every absolute path a candidate can mean, as written and with symlinks
    resolved, folded.

    A leading `~` is read as each home folder and `~+` as the cwd; a relative
    candidate is taken against `base`. The resolved form also collapses the
    POSIX `//` prefix that abspath keeps.
    """
    forms = [candidate]
    if candidate.startswith("~"):
        rest = candidate[1:]
        if rest[:1] == "+" and (len(rest) == 1 or rest[1] in "/\\"):
            forms = [cwd + rest[1:]]
        elif not rest or rest[0] in "/\\":
            forms = [home + rest for home in homes]
        try:
            forms.append(os.path.expanduser(candidate))
        except (KeyError, ValueError):
            pass
    out: list[str] = []
    for form in forms:
        try:
            path = os.path.abspath(form if os.path.isabs(form) else os.path.join(base, form))
        except (TypeError, ValueError):
            continue
        out.append(_fold(path))
        out.append(_fold(_real(path)))
    return out


def _names_store(
    text: str,
    roots: tuple[str, ...],
    bases: list[str],
    homes: list[str],
    cwd: str,
    *,
    whole: bool,
    stars: int = 0,
) -> bool:
    """True when the text names a root: holding it anywhere, as a whole
    (`whole`), or through any path-like piece of it, in any home or cwd
    spelling and any brace expansion, against any base. A glob's `**` is
    read as _under reads it for `stars`."""
    for spelling in _spellings(text, homes, cwd):
        for variant in _brace_variants(spelling):
            folded = _fold(variant)
            if any(_holds_root(folded, root) for root in roots):
                return True
            candidates = [variant] if whole else []
            candidates.extend(p for p in _PATH_BREAK.split(variant) if _pathlike(p))
            for candidate in candidates:
                for base in bases:
                    forms = _abs_forms(candidate, base, homes, cwd)
                    if any(_under(path, root, stars) for path in forms for root in roots):
                        return True
    return False


@functools.lru_cache(maxsize=None)
def _word_names(
    word: str, roots: tuple[str, ...], cwd: str, homes: tuple[str, ...], whole: bool, stars: int = 0
) -> bool:
    """_names_store for one shell word or raw chunk against the cwd, memoized:
    a long command repeats its words across segments and separator sets."""
    return _names_store(word, roots, [cwd], list(homes), cwd, whole=whole, stars=stars)


@functools.lru_cache(maxsize=None)
def _words(text: str) -> tuple[str, ...]:
    """The shell words of a text, or none when its quoting does not parse."""
    try:
        return tuple(_tokenize(text))
    except ValueError:
        return ()


@functools.lru_cache(maxsize=None)
def _bash_names(
    segment: str, roots: tuple[str, ...], cwd: str, homes: tuple[str, ...], stars: int = 0, inner: bool = False
) -> bool:
    """True when one shell segment names a root.

    The whole text is searched for a root; each shell word counts whole and by
    its pieces; each whitespace-separated chunk of the raw text counts by its
    pieces too, since it keeps what shlex drops (an unquoted Windows backslash
    path) and still reads a segment whose quoting does not parse. A segment
    with a $'...' word or a `$"` is read in each of its _quote_readings. A
    glob's `**` is read as _under reads it for `stars`. With `inner` (a
    command that hands text to a shell, _hands_text_to_a_shell), each word
    is read as that shell reads it too (_inner_words).
    """
    texts = _quote_readings(segment)
    for text in texts:
        for spelling in _spellings(text, list(homes), cwd):
            folded = _fold(spelling)
            if any(_holds_root(folded, root) for root in roots):
                return True
        if any(_word_names(word, roots, cwd, homes, True, stars) for word in _words(text)):
            return True
        if any(_word_names(chunk, roots, cwd, homes, False, stars) for chunk in text.split()):
            return True
        if inner and any(_word_names(word, roots, cwd, homes, True, stars) for word in _inner_words(text)):
            return True
    return False


# How many levels down the text a shell runs in a command is read again (_shell_payloads): a command that hands text
# to a shell past it is refused (_unread_hand_off).
_PAYLOAD_DEPTH = 3


# A shell by its name, and the commands that run text they are handed as shell code: `eval`, `source`, and those that
# hand their arguments to a shell (`watch`, `su -c`, `ssh`, `tmux` and the others).
_SHELL_NAME = re.compile(r"(?:ba|da|z|k|mk|a|ya|c|tc|rba)?sh[0-9.]*|fish|busybox")
# The shells _SHELL_NAME names, by name, for a glob to be matched against (_may_be_a_shell).
_SHELL_NAMES = ("sh", "bash", "dash", "zsh", "ksh", "mksh", "ash", "yash", "csh", "tcsh", "rbash", "fish", "busybox")
_SHELL_RUNNERS = re.compile(
    rf"{_SHELL_NAME.pattern}|eval|source|su|runuser|script|flock|watch|parallel|tmux|screen|ssh"
)
# The commands that run another command a later word of theirs names, where a shell's name counts as a command word:
# the wrappers of _EXEC_WRAPPERS, those that run a command for each input or file, and those that run the command after
# their own options in another scheduling, sandbox, namespace, tracer or project environment (`uv run`, `chrt`,
# `taskset`, `prlimit`, `setpriv` and the like).
_COMMAND_HANDERS = _EXEC_WRAPPERS | {
    "xargs", "find", "parallel", "flock", "watch", "uv", "uvx", "chrt", "taskset", "prlimit", "setpriv", "chroot",
    "unshare", "nsenter", "numactl", "cgexec", "runcon", "sg", "strace", "ltrace", "valgrind", "firejail", "bwrap",
    "systemd-run", "xvfb-run", "dbus-run-session", "faketime", "fakeroot", "unbuffer", "pkexec", "catchsegv", "npx",
    "bunx", "pnpx", "npm", "pnpm", "yarn", "bun", "pipx", "poetry", "pdm", "hatch", "conda", "mamba",
}  # fmt: skip
# A command word the reading cannot name, as bash reads it: one that expands a parameter or a substitution, a glob (a
# `[` opens one only with a `]` after it, so the test command `[` is none), or a brace list or sequence, whose command
# bash finds only as it runs (`$SHELL -c`, `/bin/ba[s]h -c`, `{bash,} -c`).
_OPAQUE_WORD = re.compile(r"[$`*?]|\[.*\]|\{[^{}]*(?:,|\.\.)[^{}]*\}", re.DOTALL)
# The options that hand a word to be run as code: env's `-S` (`--split-string`), which splits a string into the
# command it runs, mapfile's and readarray's `-C`, whose callback bash evaluates, and npx's and `npm exec`'s `-c`
# (`--call`), which a shell runs.
_ENV_SPLIT = re.compile(r"-[A-Za-z]*S.*|--split-string(?:=.*)?|--sp(?:l(?:i(?:t(?:-(?:s(?:t(?:r(?:i(?:n)?)?)?)?)?)?)?)?)?(?:=.*)?", re.DOTALL)
_CALLBACK = re.compile(r"-[A-Za-z]*C.*", re.DOTALL)
_NPX_CALL = re.compile(r"-c|--call(?:=.*)?", re.DOTALL)
# make's `--eval` (`-E`), whose text make reads as a makefile, its recipes run by a shell.
_MAKE_EVAL = re.compile(r"-E.*|--eval(?:=.*)?|--ev(?:a)?(?:=.*)?", re.DOTALL)
# What makes bash evaluate text in single quotes later, a `$(...)` in it included: a prompt it expands (`PS4` under
# `set -x`, `${x@P}`), arithmetic (`((`, `$[`, `let`, a subscript), a `-v` or `-R` test of a subscript, the subscript
# `printf -v` assigns to, and a declaration that evaluates a value as arithmetic. The words of _EVALUATING_WORDS count
# as a command word, `-v` and `-R` as an operand of `test`, `[` or `[[`, and `-v` as one of `printf` (_evaluates_later);
# in a text whose quoting does not parse, anywhere.
_EVALUATED_LATER = re.compile(r"PS[0-4]|@P|\(\(|\$\[")
_EVALUATING_WORDS = frozenset({"let", "declare", "typeset", "local", "readonly"})
_EVALUATED_ANYWHERE = re.compile(r"\blet\b|\s-[vR]\s|\b(?:declare|typeset|local|readonly)\b")


def _command_words(words: list[str]) -> list[int]:
    """Where in a segment's words, as bash reads them, a command runs that a shell's name could stand for: the
    segment's command word past its leading assignments, keywords and redirections, and, after a command that runs
    another a later word names (_COMMAND_HANDERS: `sudo`, `env`, `xargs`, `find -exec`, `uv run` and the others),
    each later word that is a shell's name (_SHELL_NAME), `eval`, or one that may name a shell the reading cannot see
    (_may_be_a_shell). A word that only stands among another command's arguments, `rg -g '**/*.py' source` say, is
    none."""
    head = len(words) - len(_strip_leading_noise(words))
    if head >= len(words):
        return []
    found = [head]
    if words[head].rpartition("/")[2] in _COMMAND_HANDERS:
        found += [
            index
            for index in range(head + 1, len(words))
            if _SHELL_NAME.fullmatch(words[index].rpartition("/")[2]) or words[index] == "eval" or _may_be_a_shell(words[index])
        ]
    return found


def _unnamed(words: list[str], index: int) -> bool:
    """Whether the command word at `words[index]` (_command_words) is one the reading cannot name: the segment's own
    command word that holds what _OPAQUE_WORD finds, or a later one that may name a shell (_may_be_a_shell)."""
    if index == _command_words(words)[0]:
        return _OPAQUE_WORD.search(words[index]) is not None
    return _may_be_a_shell(words[index])


def _may_be_a_shell(word: str) -> bool:
    """Whether a later word of a command that runs another (_COMMAND_HANDERS), as bash reads it, may name a shell the
    reading cannot see: one that expands a parameter or a substitution, holds a brace list or sequence, or holds a
    glob whose last path piece matches a shell's name (`/bin/ba[s]h`); an assignment word (`PATH=$HOME/bin`) is none."""
    if _ANY_ASSIGNMENT.match(word):
        return False
    if "$" in word or "`" in word or _BRACE_LIST.search(word):
        return True
    name = word.rpartition("/")[2]
    return bool(re.search(r"[*?\[]", name)) and any(fnmatch.fnmatchcase(shell, name) for shell in _SHELL_NAMES)


def _option_values(rest: list[str], option: re.Pattern[str], short: str) -> list[str]:
    """The values `rest` gives an option `option` matches: the word after it where it ends in its short letter
    `short` or is its long name with no `=`, else the part after its letter or its `=`."""
    values: list[str] = []
    for index, word in enumerate(rest):
        if word == "--":
            break
        if not option.fullmatch(word):
            continue
        if word.startswith("--"):
            values.append(word.partition("=")[2] if "=" in word else "".join(rest[index + 1 : index + 2]))
        elif word.endswith(short):
            values.append("".join(rest[index + 1 : index + 2]))
        else:
            values.append(word[word.index(short) + 1 :])
    return values


def _code_words(words: list[str], index: int) -> list[str] | None:
    """The text the command at `words[index]` hands on to be run as code, beside a shell's: env's `-S` string, trap's
    action, mapfile's and readarray's `-C` callback, and npx's and `npm exec`'s `-c`; None where that command is none
    of them."""
    name = words[index].rpartition("/")[2]
    rest = words[index + 1 :]
    if name == "env":
        return _option_values(rest, _ENV_SPLIT, "S") or None
    if name == "trap":
        actions = [word for word in rest if not word.startswith("-")]
        return actions[:1] or None
    if name in ("mapfile", "readarray"):
        return _option_values(rest, _CALLBACK, "C") or None
    if name == "npx" or (name in ("npm", "pnpm") and "exec" in rest):
        return _option_values(rest, _NPX_CALL, "c") or None
    if name in ("make", "gmake"):
        return _option_values(rest, _MAKE_EVAL, "E") or None
    if name == "git":
        values = [rest[at + 1] for at in range(len(rest) - 1) if rest[at] == "-c"]
        return [value.partition("=")[2].removeprefix("!") for value in values if "=" in value] or None
    return None


def _segment_hands_off(words: list[str]) -> bool:
    """Whether one segment's words, as bash reads them, hand text to a shell or to be run as code: a command word
    (_command_words) that names a shell runner (_SHELL_RUNNERS) by its name or a path to it, is `.`, is one the
    reading cannot name (_OPAQUE_WORD), or hands a word on as code (_code_words)."""
    for index in _command_words(words):
        word = words[index]
        name = word.rpartition("/")[2]
        if name == "." or _SHELL_RUNNERS.fullmatch(name) or _unnamed(words, index) or _code_words(words, index):
            return True
    return False


def _backquoted(text: str) -> bool:
    """Whether `text`, read without its comments and heredoc bodies (_lexable), holds a backquote outside single quotes
    and after no backslash: a backquote substitution, whose body bash reads again, its backslashes taken out first."""
    quote = ""
    index, size = 0, len(text)
    while index < size:
        char = text[index]
        if char == "\\" and quote != "'":
            index += 2
            continue
        if char == "'" and quote != '"':
            quote = "" if quote == "'" else "'"
        elif char == '"' and quote != "'":
            quote = "" if quote == '"' else '"'
        elif char == "`" and quote != "'":
            return True
        index += 1
    return False


@functools.lru_cache(maxsize=256)
def _hands_text_to_a_shell(command: str, blind: bool = False) -> bool:
    """Whether the command may hand text it holds to a shell that runs it as code: a segment of it hands some on
    (_segment_hands_off), it holds a backquote substitution, or bash may run a heredoc body of it (_shell_structure).
    The segments are read without the comments and heredoc bodies, whose text bash reads as no word of the command,
    where _shell_structure reads them; where it is unsure, as written and, beside that, without its comments and
    heredoc bodies as _lexable reads them, and a command whose quoting does not parse counts, failing closed, unless
    `blind`, where its pieces cut blind to quotes are read too (_blind_pieces), each that starts inside quotes left
    out: a word that only still holds a quote is no hand-off."""
    structure = _shell_structure(command)
    if structure is not None:
        if structure.backquotes or any(body.runs for body in structure.heredocs):
            return True
        skeleton = _skeleton(command, structure)
        segments = _quoted_segments(skeleton)
        if segments or not skeleton.strip():
            return any(_segment_hands_off(words) for words in segments)
    lexable = _lexable(command)
    segments = _quoted_segments(command)
    if not segments and command.strip():
        if not blind:
            return True
        segments = [words for text in (command, lexable) for inside, words in _blind_pieces(text) if not inside and words]
    segments += _quoted_segments(lexable)
    return any(_segment_hands_off(words) for words in segments) or _backquoted(command) or _backquoted(lexable)


def _written_words(text: str) -> list[tuple[str, str]]:
    """Each word of `text` as written and as bash reads it: by the one lexer that follows bash (_bash_lex) where it
    reads the text exactly, else by _words, each word then counting as written as it reads."""
    lexemes = _bash_lex(text)
    if lexemes is None:
        return [(word, word) for word in _words(text)]
    return [(text[lexeme.start : lexeme.end], lexeme.text) for lexeme in lexemes if lexeme.kind == "word"]


def _inner_words(text: str, depth: int = 3) -> tuple[str, ...]:
    """The words a shell reads in the words of `text`, as bash hands them over, for a command that hands text to a
    shell: each word that held a quote, a backslash or a `$` as written (_written_words), or holds one as bash reads
    it, read again as shell words from the text bash hands over with its marks taken out (_unmarked), its quotes
    removed and its globs left to match as the shell matches them; and theirs in turn, `depth` levels down. So
    `eval 'rm .git/"u"*/pin.json'` reads `.git/u*/pin.json`, and `eval rm .git/u\\*/pin.json` reads
    `.git/u*/pin.json`, the `*` a glob for the shell eval hands it to."""
    out: list[str] = []
    for written, read in _written_words(text):
        if any(char in written or char in read for char in "'\"\\$"):
            word = _unmarked(read)
            out.extend(_words(word))
            if depth > 1:
                out.extend(_inner_words(word, depth - 1))
    return tuple(out)


def _exempt_operand(segment: str) -> str | None:
    """The script operand of a segment shaped like an exempt call, or None.

    After the leading assignment, keyword and group-opener strip, the segment
    must lead with `uv run` or a python and name the script right after it:
    an option first (`uv run --with x`, `python -c ...`) is not exempt, so no
    payload can sit ahead of the pinned path. The one exception is the kernel
    start form on a pinned repository: the recorded start path, then exactly
    `-I -S -B`, then the script. A wrapper (`env`, `sudo`, `bash -c`) leads
    with another word and is never exempt.
    """
    if any(marker in segment for marker in _EXEMPT_REFUSED):
        return None
    try:
        words = _tokenize(segment)
    except ValueError:
        return None
    rest = _strip_leading_noise(words)
    if any(_EXEMPT_UNSAFE_ASSIGNMENT.match(w) for w in words[: len(words) - len(rest)]):
        return None
    if len(rest) > 4 and rest[:4] == [_kernel_start(), *_KERNEL_START_FLAGS]:
        return rest[4]
    if len(rest) >= 3 and rest[0] == "uv" and rest[1] == "run":
        return rest[2]
    if len(rest) >= 2 and _EXEMPT_PYTHON.match(rest[0]):
        return rest[1]
    return None


@functools.lru_cache(maxsize=64)
def _command_rebinds(command: str) -> bool:
    """True when some segment of the command can change what a later `uv` or
    `python` resolves to, or the environment it runs with: a rebinding builtin
    or keyword at a segment head (_REBINDING_WORDS), or one of the shapes the
    head scan cannot reach (_rebinding_text): `((` or `$[`, a mutation where
    bash evaluates arithmetic (a `[[ ... -eq NAME=1 ]]` test, a `${...}`
    substring, a subscript in a `${...}`, in an assignment word or in a test
    with `-v` or `-R`), any mention of the hash or alias arrays, a `${...}`
    whose operator assigns, and an assignment to an interpreter or path
    variable whose value opens a substitution. Read under every separator
    set, quote-blind like them. A head behind `command` or `time`
    (_CURRENT_SHELL_WRAPPERS) is read as a head."""
    if _rebinding_text(command):
        return True
    for separators in _STORE_SEPARATOR_SETS:
        for segment in re.split(separators, command):
            try:
                words = _tokenize(segment)
            except ValueError:
                words = segment.split()
            if _segment_rebinds(words):
                return True
    return False


def _segment_rebinds(words: list[str]) -> bool:
    """True when one segment's words rebind at its head (see _command_rebinds).
    A loop, not a recursion, over the wrappers ahead of the head, and a bounded
    one: each pass re-reads the rest of the segment, so a run of more wrappers
    than _MAX_WRAPPERS counts as a rebind (fail closed) rather than costing
    time quadratic in its length."""
    for _ in range(_MAX_WRAPPERS + 1):
        rest = _strip_leading_noise(words)
        prefix = words[: len(words) - len(rest)]
        if any(w.lower().lstrip(_GROUP_OPENERS) in _REBINDING_KEYWORDS for w in prefix):
            return True
        if not rest:
            return any(_ANY_ASSIGNMENT.match(w) for w in prefix)
        head = rest[0]
        if head not in _CURRENT_SHELL_WRAPPERS:
            break
        index = 1
        while index < len(rest) and rest[index].startswith("-"):
            option = rest[index]
            index += 1
            if option == "--":
                break
            if head == "command" and ("v" in option or "V" in option):
                return False
        words = rest[index:]
    else:
        return True
    if head in _REBINDING_WORDS or _ANY_ASSIGNMENT.match(head):
        return True
    if _OPEN_SUBSCRIPT_HEAD.match(head) and _ANY_ASSIGNMENT.match(" ".join(rest)):
        return True
    if "()" in head or (len(rest) > 1 and rest[1].startswith("()")):
        return True
    return head == "printf" and len(rest) > 1 and rest[1].startswith("-v")


def _operand_path(operand: str, cwd: str) -> str | None:
    """The operand as an absolute path, a relative one joined to cwd, with its
    `.` and `..` steps still in it (see _is_pinned).

    No `~` or variable expansion: a script spelled that way is not exempt,
    which fails closed (recall off), never open.
    """
    try:
        return operand if os.path.isabs(operand) else os.path.join(cwd, operand)
    except (TypeError, ValueError):
        return None


def _is_pinned(path: str | None) -> bool:
    """True when the path is a pinned script as written (lexically, `.` and
    `..` folded away) AND leads to one when walked step by step with its
    symlinks resolved, so a `..` that leaves a symlinked folder for another
    file of the pinned name is not exempt.

    A path longer than _MAX_RESOLVED is never exempt: its `..` steps are
    still in it, and realpath on such a path costs time in the square of its
    length. Withholding the exemption fails closed."""
    if path is None or len(path) > _MAX_RESOLVED:
        return False
    try:
        lexical = os.path.normcase(os.path.abspath(path))
    except (TypeError, ValueError):
        return False
    if lexical not in _pinned_scripts():
        return False
    return os.path.normcase(_real(path)) in _pinned_real_scripts()


def _exempt_segment(segment: str, cwd: str, command: str) -> bool:
    """True when the segment runs one of the pinned recall scripts.

    Checked per segment, never on the whole command, and pinned by path, not
    by basename.
    """
    operand = _exempt_operand(segment)
    if not operand:
        return False
    if not os.path.isabs(operand) and _CHDIR.search(command):
        return False
    absolute = _operand_path(operand, cwd)
    return _is_pinned(absolute)


# --- Latch-path rule ----------------------------------------------------------
# Decision 11: while a latch is present, whatever it holds, a model tool call
# may read the latch but not change it. Only mem_recall.py changes it: `latch`
# writes or replaces it, and `unlatch` removes it when it carries the caller's
# run_id. The latch path is matched as the store rule matches the store, every
# spelling, glob, brace expansion and symlink included, and the pinned script
# exemption applies to it per segment. In a Bash segment the latch's file name
# on its own counts too (_names_file_name), so a `cd` into its folder is no
# way around the rule.
#
# The tools that write files (_LATCH_CHANGING_TOOLS) are denied on the path.
# Read, Grep and Glob only read, so this rule does not look at them, and they
# are the way to read the latch. A Bash segment that names the latch is
# denied, a read included: bash has more ways to bind a name, run text as code
# or carry a path on to another command than any list of reads could rule
# out, so the guard cannot tell from a command's text that one only reads.
# The one segment that names it and is let through is one where no command
# bash runs names it (_named_by_bash): the name stands inside quotes, after an
# escape or in a comment, outside any heredoc body.
_LATCH_CHANGING_TOOLS = frozenset({"Bash", "Write", "Edit", "MultiEdit", "NotebookEdit"})

# A pipe, `|` or `|&`, but not `||`, read quote-blind: where a heredoc's sink
# stands in a group, a subshell, a loop or a function, a pipe anywhere in the
# command can reach its body (_without_heredoc_data).
_PIPE = re.compile(r"(?<!\|)\|(?!\|)")


# --- One reading of a command, as bash reads it ------------------------------------
# What tells where a command bash runs names what a rule keeps, and what the
# quote readings read, is one lexer
# (_bash_lex): it cuts a command into words and operators where bash cuts it,
# and reads each word's quoting as bash reads it, for everything on the closed
# list (plain text, single and double quotes, backslash escapes, `$'...'` and
# `$"..."`, line continuations), for every operator and separator (`;`, `&`,
# `&&`, `||`, `|`, `|&`, a line break, and the redirections `<`, `>`, `>>`,
# `<>`, `<&`, `>&`, `&>`, `&>>`, `>|`, `<<`, `<<-`, `<<<`, a number before any
# of them), a backslash before any of those characters, a `#` that starts a
# word, and a heredoc's body. A `$` before a quote opens an ANSI-C or locale
# quote only where bash reads it so: not as the second `$` of `$$`, which bash
# reads as one parameter, nor inside a quote; after any other special
# parameter (`$?`, `$!`, `$#`, `$-`, `$0` to `$9`, `$@`, `$*`) the `$` is the
# parameter's, so the quote that follows is a plain one.
#
# Wherever it meets what it does not model exactly, it gives no reading (None),
# and a segment that names a kept path is then refused: a command or process substitution
# or arithmetic (`$(`, a backquote, `$[`, `<(`, `>(`), a `${...}` whose body
# holds a quote, a backslash, a `$`, a backquote, a brace or a paren, a `(` or
# `)` outside quotes (a subshell, a function, a `case` pattern, an extglob
# group, arithmetic), a compound command's keyword or a group's brace where a
# command starts (`if`, `then`, `elif`, `else`, `fi`, `case`, `esac`, `for`,
# `select`, `while`, `until`, `do`, `done`, `function`, `coproc`, `{`, `}`), a
# `[[` test that holds an operator but `&&` and `||`, `;;` or `;&`, an
# unclosed quote, a heredoc with no delimiter line or whose unquoted body holds
# an expansion or a backslash, and a character past ASCII right before an
# ASCII byte a GB18030, GBK or Big5 locale can take into that character as its
# last byte (a digit, or one of `@[\]^`{|}~`), where bash there reads other
# words than the guard does.

_LEX_OPERATORS = (
    ";;&", "&>>", "<<<", "<<-", ";;", ";&", "&&", "||", "|&", "&>", ">>", ">&",
    "<&", ">|", "<>", "<<", "<(", ">(", ";", "&", "|", "<", ">", "(", ")", "\n",
)  # fmt: skip
# The operators that end a simple command, and of them the pipes, which join two in one pipeline.
_LEX_CONTROL = frozenset({";", "&", "&&", "||", "|", "|&", "\n"})
_LEX_PIPES = frozenset({"|", "|&"})
# The operators the lexer does not model: a `case` arm's end, a subshell, a group or a pattern's paren, a process
# substitution.
_LEX_UNSURE = frozenset({";;&", ";;", ";&", "(", ")", "<(", ">("})
_LEX_HEREDOCS = frozenset({"<<", "<<-"})
# The words that lead a compound command, a group, a function or a timed pipeline where a command starts.
_LEX_KEYWORDS = frozenset(
    {"if", "then", "elif", "else", "fi", "case", "esac", "for", "select", "while", "until", "do", "done",
     "function", "coproc", "{", "}", "]]"}
)  # fmt: skip
# The characters that end a word outside quotes.
_LEX_BREAKS = frozenset(" \t\n;&|<>()")
# A character past ASCII right before a byte a double-byte locale can take into it (see the section comment).
_LEX_WIDE_THEN_TAKEN = re.compile(r"[^\x00-\x7f][0-9@\[\\\]^`{|}~]")


class _LexUnsure(Exception):
    """A command the lexer does not model exactly: it gives no reading. Its text names what the lexer met, as a
    deny says it."""


_DOLLAR_UNSURE = {"$(": "a command substitution", "$((": "arithmetic (`$((`)", "$[": "arithmetic (`$[`)"}
# How a deny names an operator the lexer does not model.
_OPERATOR_UNSURE = {
    "(": "a `(` outside quotes", ")": "a `)` outside quotes", "<(": "a process substitution",
    ">(": "a process substitution", ";;": "a `case` arm's `;;`", ";&": "a `case` arm's `;&`",
    ";;&": "a `case` arm's `;;&`",
}  # fmt: skip


class _Lexeme(NamedTuple):
    """A word or an operator, where it stands in the command, and its text: an operator as written (with a number
    before a redirection), a word with its quoting read as bash reads it."""

    kind: str  # "word", "op", or "body" for a heredoc's body with its delimiter line
    start: int
    end: int
    text: str


class _Pending(NamedTuple):
    """A heredoc whose body starts at the next line break."""

    delimiter: str
    dash: bool
    quoted: bool


def _lex_brace(command: str, index: int, out: list[str]) -> int:
    """Read a `${...}` from `index`, at its `$`, into `out` as written; return where it ends. Only one whose body
    holds no quote, backslash, `$`, backquote, brace or paren is read: bash ends it at its first `}`, and nothing in
    it cuts the word. Any other is not modelled."""
    end = index + 2
    while end < len(command) and command[end] not in "'\"\\$`{}()":
        end += 1
    if command[end : end + 1] != "}":
        raise _LexUnsure("a `${...}` whose body holds a quote, a backslash, a `$`, a backquote, a brace or a paren")
    out.append(command[index : end + 1])
    return end + 1


# A word bash evaluates as arithmetic that cannot assign: a plain decimal integer, signed or not, or a plain name,
# blanks allowed around it. Anything else in such a place (`PATH=1`, `a[i++]`, `x+1`) counts as a binding.
_PLAIN_ARITHMETIC = re.compile(r"[ \t]*(?:[-+]?[0-9]+|[A-Za-z_][A-Za-z0-9_]*)[ \t]*")


def _lex_double(command: str, index: int, out: list[str]) -> int:
    """Read a double-quoted string's text from `index`, just past its opening quote, into `out`; return where it
    ends, just past its closing quote."""
    size = len(command)
    while index < size:
        char = command[index]
        if char == '"':
            return index + 1
        if char == "`":
            raise _LexUnsure("a backquote (a command substitution)")
        if char == "\\":
            following = command[index + 1 : index + 2]
            if following == "\n":
                index += 2
            elif following in ("$", "`", '"', "\\"):
                out.append(following)
                index += 2
            else:
                out.append(char)
                index += 1
            continue
        if char == "$":
            following = command[index + 1 : index + 2]
            if following == "{":
                index = _lex_brace(command, index, out)
                continue
            if following in ("(", "["):
                raise _LexUnsure(_DOLLAR_UNSURE["$((" if command.startswith("$((", index) else "$" + following])
            if following == "$":
                out.append("$$")
                index += 2
                continue
        out.append(char)
        index += 1
    raise _LexUnsure("an unclosed double quote")


def _lex_word(command: str, index: int, quotes: list[tuple[int, int, str]] | None = None) -> tuple[str, int, bool]:
    """Read one word from `index`: its text with its quoting read as bash reads it, where it ends, and whether any of
    it was quoted. Each `$'...'` and each `$"` it holds is noted in `quotes` as (start, end, kind)."""
    out: list[str] = []
    quoted = False
    size = len(command)
    while index < size:
        char = command[index]
        if char in _LEX_BREAKS:
            break
        if char == "\\":
            following = command[index + 1 : index + 2]
            if not following:
                raise _LexUnsure("a backslash at the end of the command")
            if following != "\n":
                out.append(following)
                quoted = True
            index += 2
            continue
        if char == "'":
            end = command.find("'", index + 1)
            if end == -1:
                raise _LexUnsure("an unclosed single quote")
            out.append(command[index + 1 : end])
            quoted = True
            index = end + 1
            continue
        if char == '"':
            index = _lex_double(command, index + 1, out)
            quoted = True
            continue
        if char == "`":
            raise _LexUnsure("a backquote (a command substitution)")
        if char == "$":
            following = command[index + 1 : index + 2]
            if following == "{":
                index = _lex_brace(command, index, out)
                continue
            if following in ("(", "["):
                raise _LexUnsure(_DOLLAR_UNSURE["$((" if command.startswith("$((", index) else "$" + following])
            if following == "$":
                # `$$` is one parameter: a quote after it is a plain quote.
                out.append("$$")
                index += 2
                continue
            if following == "'":
                end = index + 2
                while end < size and command[end] != "'":
                    end += 2 if command[end] == "\\" else 1
                if end >= size:
                    raise _LexUnsure("an unclosed `$'` quote")
                out.append(_ansi_c_text(command[index + 2 : end]))
                if quotes is not None:
                    quotes.append((index, end + 1, "ansi-c"))
                quoted = True
                index = end + 1
                continue
            if following == '"':
                if quotes is not None:
                    quotes.append((index, index + 1, "locale"))
                index = _lex_double(command, index + 2, out)
                quoted = True
                continue
        out.append(char)
        index += 1
    return "".join(out), index, quoted


def _lex_bodies(command: str, index: int, pending: list[_Pending], lexemes: list[_Lexeme]) -> int:
    """Pass over the bodies of the heredocs `pending` names, from `index`, just past the line break that ends their
    operators' line, each noted in `lexemes` as a "body" from its first line to past its delimiter line; return
    where what follows the last delimiter line starts."""
    size = len(command)
    for heredoc in pending:
        start = index
        while True:
            if index >= size:
                raise _LexUnsure("a heredoc that no delimiter line ends")
            end = command.find("\n", index)
            line = command[index : size if end == -1 else end]
            index = size if end == -1 else end + 1
            if (line.lstrip("\t") if heredoc.dash else line) == heredoc.delimiter:
                lexemes.append(_Lexeme("body", start, index, ""))
                break
            if not heredoc.quoted and any(char in line for char in "$`\\"):
                raise _LexUnsure(
                    "a heredoc with an unquoted delimiter whose body holds a `$`, a backquote or a backslash"
                )
    pending.clear()
    return index


def _lex(command: str, quotes: list[tuple[int, int, str]] | None = None) -> list[_Lexeme]:
    """The command's words and operators, as bash reads them; raises _LexUnsure where the reading is not exact (the
    section comment above)."""
    if _LEX_WIDE_THEN_TAKEN.search(command):
        raise _LexUnsure(
            "a character past ASCII right before a digit or one of @[\\]^`{|}~, which a GB18030, GBK or Big5 locale "
            "can read as part of that character"
        )
    lexemes: list[_Lexeme] = []
    pending: list[_Pending] = []
    index, size = 0, len(command)
    starts = True  # the next word stands where a command starts
    target = False  # the next word is a redirection's target
    heredoc: str | None = None  # the heredoc operator whose delimiter is the next word
    test = False  # inside a `[[ ... ]]`
    while index < size:
        char = command[index]
        if char in " \t":
            index += 1
            continue
        if command.startswith("\\\n", index):
            index += 2
            continue
        if char == "#":
            end = command.find("\n", index)
            index = size if end == -1 else end
            continue
        if char in _LEX_BREAKS:
            operator = next(op for op in _LEX_OPERATORS if command.startswith(op, index))
            if test and operator in ("&&", "||") and not target:
                # Inside `[[ ... ]]` these join two tests: they end no command.
                lexemes.append(_Lexeme("word", index, index + 2, operator))
                index += 2
                continue
            if operator in _LEX_UNSURE or target or test:
                raise _LexUnsure(_operator_unsure(operator, target, test))
            lexemes.append(_Lexeme("op", index, index + len(operator), operator))
            index += len(operator)
            if operator == "\n":
                index = _lex_bodies(command, index, pending, lexemes)
            if operator in _LEX_CONTROL:
                starts = True
            else:
                target = True
                heredoc = operator if operator in _LEX_HEREDOCS else None
            continue
        start = index
        text, index, quoted = _lex_word(command, index, quotes)
        raw = command[start:index]
        if raw.isdigit() and index < size and command[index] in "<>":
            operator = next(op for op in _LEX_OPERATORS if command.startswith(op, index))
            if operator in _LEX_UNSURE or target or test:
                raise _LexUnsure(_operator_unsure(operator, target, test))
            lexemes.append(_Lexeme("op", start, index + len(operator), raw + operator))
            index += len(operator)
            target = True
            heredoc = operator if operator in _LEX_HEREDOCS else None
            continue
        if target:
            if heredoc is not None:
                if "$" in raw:
                    raise _LexUnsure("a heredoc delimiter that holds a `$`")
                pending.append(_Pending(text, heredoc == "<<-", quoted))
            target, heredoc = False, None
        elif starts and not test:
            if raw in _LEX_KEYWORDS:
                raise _LexUnsure(f"the compound command's word `{raw}` where a command starts")
            if raw == "[[":
                test = True
            # `!` and `time` (with `-p`) lead a pipeline: a command starts after them.
            timed = raw == "time" or (raw == "-p" and lexemes and lexemes[-1].text == "time")
            if raw != "!" and not timed:
                starts = False
        elif test and raw == "]]":
            test = False
        lexemes.append(_Lexeme("word", start, index, text))
    if target or test or pending:
        raise _LexUnsure("a redirection, a `[[` or a heredoc the command ends before closing")
    return lexemes


def _operator_unsure(operator: str, target: bool, test: bool) -> str:
    """How a deny names an operator the lexer meets where it does not model it."""
    if operator in _OPERATOR_UNSURE:
        return _OPERATOR_UNSURE[operator]
    shown = "a line break" if operator == "\n" else f"`{operator}`"
    if target:
        return f"{shown} where a redirection's target or a heredoc's delimiter stands"
    return f"{shown} inside `[[ ... ]]`"


@functools.lru_cache(maxsize=256)
def _lexed(command: str) -> tuple[tuple[_Lexeme, ...] | None, str]:
    """The command's words and operators as bash reads them (_lex), and no cause; or None and what the lexer met
    that it does not model."""
    try:
        return tuple(_lex(command)), ""
    except _LexUnsure as unsure:
        return None, str(unsure)


def _bash_lex(command: str) -> tuple[_Lexeme, ...] | None:
    """The command's words and operators as bash reads them (_lex), or None where the lexer does not model it
    exactly."""
    return _lexed(command)[0]


@functools.lru_cache(maxsize=1024)
def _lexed_quotes(text: str) -> tuple[tuple[int, int, str], ...] | None:
    """Where the text holds a `$'...'` that bash reads as an ANSI-C quote, and a `$"` that opens a locale quote, as
    _bash_lex reads it; None where the lexer does not model the text exactly."""
    quotes: list[tuple[int, int, str]] = []
    try:
        _lex(text, quotes)
    except _LexUnsure:
        return None
    return tuple(quotes)


def _simple_commands(lexemes: tuple[_Lexeme, ...]) -> list[list[_Lexeme]]:
    """The command's simple commands, each a list of its lexemes but the operators that end it."""
    simples: list[list[_Lexeme]] = [[]]
    for lexeme in lexemes:
        if lexeme.kind == "body":
            continue
        if lexeme.kind == "op" and lexeme.text in _LEX_CONTROL:
            simples.append([])
            continue
        simples[-1].append(lexeme)
    return [simple for simple in simples if simple]


# The `[[ ... ]]` operators that compare numbers, evaluating each operand as arithmetic, and the special parameters
# whose value is always a number.
_ARITHMETIC_TESTS = frozenset({"-eq", "-ne", "-lt", "-le", "-gt", "-ge"})
_NUMERIC_PARAMETERS = frozenset({"$#", "$?", "$$", "$!", "${#}", "${?}", "${$}", "${!}"})


def _lexed_rebinds(reading: str, simple: list[_Lexeme]) -> bool:
    """True when one simple command of `reading`, as _bash_lex read it, can change command lookup or the environment
    a command runs with: its words as bash reads them, past its redirections, rebind (_segment_rebinds), so a
    builtin's name spelled with quotes, `$'...'` or a backslash counts as that builtin; or its command name, past
    any `!`, assignment, and `command` or `time` with their options, comes from an expansion (a `$` in the word as
    written), which can run any builtin (`set -- export; $1 PATH=...`); or it is a test (`[[`, `test` or `[`) with a
    word bash evaluates as arithmetic, or may, that is not plain (_test_arithmetic)."""
    words: list[str] = []
    written: list[str] = []
    index = 0
    while index < len(simple):
        lexeme = simple[index]
        if lexeme.kind == "op":
            index += 2
            continue
        words.append(lexeme.text)
        written.append(reading[lexeme.start : lexeme.end])
        index += 1
    if _segment_rebinds(words):
        return True
    head = 0
    while head < len(words):
        if written[head] == "!" or _ASSIGNMENT.match(written[head]):
            head += 1
        elif words[head] in _CURRENT_SHELL_WRAPPERS:
            head += 1
            while head < len(words) and words[head].startswith("-") and words[head - 1] != "--":
                head += 1
        else:
            break
    if head < len(words) and words[head] in _TEST_HEADS and _test_arithmetic(words, written, head):
        return True
    return head < len(words) and "$" in written[head]


# The tests whose operands bash may evaluate as arithmetic: `[[` compares numbers so (`[[ 1 -eq PATH=1 ]]`), and all
# three evaluate the subscript of a `-v` or `-R` operand (`test -v 'a[PATH=1]'`). `test` and `[` read a number
# operand as a plain number in bash 5.2, but count the same: fail closed.
_TEST_HEADS = frozenset({"[[", "test", "["})
_NAME_TESTS = frozenset({"-v", "-R"})


def _plain_operand(word: str, written: str) -> bool:
    """True when a test operand bash evaluates as arithmetic, read as bash reads it (`word`), cannot assign: a plain
    number or name (_PLAIN_ARITHMETIC), or one of the special parameters whose value is always a number, as written
    (`$#`, `"$?"`)."""
    return _PLAIN_ARITHMETIC.fullmatch(word) is not None or written.strip('"') in _NUMERIC_PARAMETERS


def _test_arithmetic(words: list[str], written: list[str], head: int) -> bool:
    """True when a test whose name stands at `head` holds a word bash evaluates as arithmetic, or may, that is not
    plain (_plain_operand), each word read as bash reads it, its quotes removed: an operand on either side of `-eq`,
    `-ne`, `-lt`, `-le`, `-gt` or `-ge`, and the operand of `-v` or `-R` (a name, its subscript evaluated)."""
    for index in range(head + 1, len(words)):
        word = words[index]
        if word in _ARITHMETIC_TESTS:
            for operand in (index - 1, index + 1):
                if head < operand < len(words) and not _plain_operand(words[operand], written[operand]):
                    return True
        elif word in _NAME_TESTS and index + 1 < len(words):
            operand = words[index + 1]
            if operand not in ("]", "]]") and not _plain_operand(operand, written[index + 1]):
                return True
    return False


@functools.lru_cache(maxsize=64)
def _lexed_command_rebinds(reading: str) -> bool:
    """True when a simple command of `reading`, as bash reads it, binds (_lexed_rebinds). Where _bash_lex does not
    read it, true when it holds, quote-blind, a test (`[[`, `test` or `[`) and a `-eq`, `-ne`, `-lt`, `-le`, `-gt`,
    `-ge`, `-v` or `-R`: such a word may be arithmetic in quotes, which the quote-blind scan (_arithmetic_rebinds)
    does not read, so it counts as a binding, failing closed."""
    lexemes = _bash_lex(reading)
    if lexemes is None:
        tests = _TEST_BOUND.search(reading) or _TEST_COMMAND.search(reading)
        return bool(tests and (_ARITH_COMPARISON.search(reading) or _NAME_OPERAND.search(reading)))
    return any(_lexed_rebinds(reading, simple) for simple in _simple_commands(lexemes))


class _ReadingView(NamedTuple):
    """One reading of a command as _bash_lex reads it, worked out once however many of its segments name what a rule
    keeps: its lexemes or what the lexer met that it does not model (`cause`), each simple command (_simple_commands)
    with where it starts and ends, its heredoc bodies with where each starts and ends, and whether those spans come
    in the order of the text (so _spans_over finds the ones over a segment by bisection)."""

    lexemes: tuple[_Lexeme, ...] | None
    cause: str
    simples: tuple[tuple[int, int, list[_Lexeme]], ...]
    simple_ends: tuple[int, ...]
    bodies: tuple[tuple[int, int], ...]
    body_ends: tuple[int, ...]
    ordered: bool


def _in_order(spans) -> bool:
    """True when the spans' starts and ends both rise, or stay, from each span to the next."""
    return all(one[0] <= two[0] and one[1] <= two[1] for one, two in zip(spans, spans[1:]))


@functools.lru_cache(maxsize=64)
def _reading_view(reading: str) -> _ReadingView:
    """The _ReadingView of `reading`."""
    lexemes, cause = _lexed(reading)
    if lexemes is None:
        return _ReadingView(None, cause, (), (), (), (), True)
    simples = tuple((simple[0].start, simple[-1].end, simple) for simple in _simple_commands(lexemes))
    bodies = tuple((lexeme.start, lexeme.end) for lexeme in lexemes if lexeme.kind == "body")
    return _ReadingView(
        lexemes,
        cause,
        simples,
        tuple(span[1] for span in simples),
        bodies,
        tuple(span[1] for span in bodies),
        _in_order(simples) and _in_order(bodies),
    )


def _spans_over(spans, ends: tuple[int, ...], ordered: bool, first: int, last: int):
    """The spans (each led by where it starts and ends) that overlap `first` to `last`, in the order given: found by
    bisection on `ends` where the spans come in the order of the text (`ordered`), else by reading them all."""
    if not ordered:
        yield from (span for span in spans if span[0] < last and first < span[1])
        return
    index = bisect.bisect_right(ends, first)
    while index < len(spans) and spans[index][0] < last:
        yield spans[index]
        index += 1


def _named_by_bash(reading: str, first: int, last: int, names, spelled: str = "") -> str | None:
    """Whether a segment that names what a rule keeps, found by a split of the command blind to quotes and standing
    at `first` to `last` of `reading`, the command before its heredoc data was cut out, names it where bash runs it:
    None where it does not, so the rule lets the segment through; else why the rule refuses it, as a deny says it,
    empty where a simple command bash runs names it, which needs no more words.

    A simple command, as the one lexer that follows bash (_bash_lex) cuts `reading`, that overlaps the segment and
    names what the rule keeps (`names`, reading the simple command as `spelled` holds it: the reading with its marks
    (_star_marks) where the rule reads them, else as `reading` holds it) names it, whatever it does with it: a read
    too, since the guard cannot tell from a command's text all that bash does with a path it names. Where no such
    simple command names it, the split found the name where bash runs no command on it (inside quotes, after an
    escape, in a comment) and the segment is let through, unless it stands in a heredoc body, which bash hands to a
    command as its input. Where the lexer does not read the command exactly, it cannot tell, and the segment is
    refused.

    The reading is worked out once for each command (_reading_view), and the simple commands and heredoc bodies over
    a segment are found by bisection, so a command of many segments costs time in step with its length."""
    view = _reading_view(reading)
    if view.lexemes is None:
        return (
            f"the command holds {view.cause}, which the guard does not read as bash does, so it cannot tell that no "
            "command bash runs names it"
        )
    spelled = spelled or reading
    for start, end, _simple in _spans_over(view.simples, view.simple_ends, view.ordered, first, last):
        if names(spelled[start:end]):
            return ""
    if next(_spans_over(view.bodies, view.body_ends, view.ordered, first, last), None) is not None:
        return "it stands in a heredoc's body, which a command reads as its input"
    return None


def _heredoc_span(cuts: list[tuple[int, int, str]], first: int, last: int) -> tuple[int, int]:
    """Where the span `first` to `last` of a text _cut made with `cuts` stands in the text before the cut: a span
    that reaches into a cut's kept text reaches the whole of what that cut replaced."""

    def back(position: int, inside: int) -> int:
        shift = 0
        for start, end, kept in cuts:
            if position < start + shift:
                break
            if position < start + shift + len(kept):
                return (start, end)[inside]
            shift += len(kept) - (end - start)
        return position - shift

    return back(first, 0), back(last, 1)


def _split_at(separators: str, text: str) -> list[tuple[int, str]]:
    """re.split(separators, text), each piece with where it starts."""
    pieces: list[tuple[int, str]] = []
    start = 0
    for match in re.finditer(separators, text):
        pieces.append((start, text[start : match.start()]))
        start = match.end()
    pieces.append((start, text[start:]))
    return pieces


# The latch's file name on its own, beside its path: a `cd` into the artifacts
# folder and then `rm .mem-state.json`, a `find -name .mem-state.json -delete`,
# a path an interpreter joins at run time (`os.path.join(dir, '.mem-state.json')`)
# and a `**/` glob all name the file without spelling its path, and so does a
# glob that spells the name (_glob_spells). The name
# counts when nothing that could extend it (a letter, digit, `_`, `.` or `-`)
# sits right before it and nothing that would continue it sits right after,
# past any trailing dots: Windows drops those from a file name, so there
# `.mem-state.json.` is the latch. A path needs no such step: on Windows
# os.path.abspath calls GetFullPathNameW, which trims trailing dots the way
# opening the path would, and elsewhere `<store>.` is another folder.
_NAME_EXTENDS = re.compile(r"[A-Za-z0-9_.-]")


def _dot_glob(word: str) -> bool:
    """A glob that starts with a literal dot and holds a literal character
    after it (`.m*`, `.mem-state.js?n`, `.*json`). A bare `.*`, `.??*` or
    `.[!.]*`, which matches every dotfile, is not one: it is how a search
    such as `find -not -path '*/.*'` skips hidden folders."""
    if not word.startswith(".") or not _GLOB_CHARS.search(word):
        return False
    return bool(re.sub(r"\[[^\]]*\]|[*?\ue02a\ue02c\ue02d]", "", word[1:]))


@functools.lru_cache(maxsize=256)
def _names_file_name(segment: str, name: str) -> bool:
    """True when the segment holds the file name `name` on its own (a `name`
    that starts with a separator, wherever it stands), or a word piece whose
    last step is a _dot_glob that matches it (_glob_matches_name).
    Read with quotes taken out, backslashes taken out or read as separators, in
    each of its _quote_readings, each extglob group read as a `*` and each
    brace expansion expanded."""
    target = _fold(name)
    texts = _quote_readings(segment)
    for text in texts:
        plains = (_QUOTING.sub("", text), re.sub(r"[\"']", "", text.replace("\\", "/")))
        for plain in dict.fromkeys(plains):
            for spelling in dict.fromkeys((plain, _EXTGLOB.sub("*", plain))):
                for variant in _brace_variants(spelling):
                    folded = _fold(variant)
                    start = folded.find(target)
                    while start != -1:
                        end = start + len(target)
                        while folded[end : end + 1] == ".":
                            end += 1
                        if (start == 0 or target[0] in "/\\" or not _NAME_EXTENDS.match(folded[start - 1])) and (
                            end == len(folded) or not _ROOT_CONTINUES.match(folded[end])
                        ):
                            return True
                        start = folded.find(target, start + 1)
                    for piece in _PATH_BREAK.split(variant):
                        last = _fold(piece.replace("\\", "/").rsplit("/", 1)[-1])
                        if _dot_glob(last) and _glob_matches_name(target, last):
                            return True
    return False


# --- A glob that spells a kept name -----------------------------------------------
# A glob names a kept file, led by a dot or not, where both hold:
#   - it can match the kept file, its `*`, `?` and brackets matching a leading dot, and crossing `/` in the pattern of a
#     path test of find's (_FIND_PATH_TESTS) and in a pathspec of git's;
#   - its literal text holds a distinctive part of the name: for a kept file (the latch, the two history files), its
#     name without its leading dot and its extension (`mem-state`, `pin-history`, `run-history`); for a kept folder, its
#     last two names (`.git/ucg`, `.ultracode-goal/recall`), or its last name with a `/` beside it (`ucg/`)
#     (_spells_part).
# So `find . -name '*mem-state*' -delete` names the latch, and `find . -path '*/.git/ucg/*' -delete` the folder that
# holds pin copy 1, while `find . -name '*.json' -delete` names nothing kept: it walks into them, a stated limit.
_FIND_PATH_TESTS = frozenset({"-path", "-ipath", "-wholename", "-iwholename"})
_FIND_ANY_CASE = re.compile(r"(?<!\S)-i(?:name|path|wholename)(?!\S)")
_WILDCARD = re.compile(r"\[[!^]?\]?[^\]]*\]|[*?\ue02a\ue02c\ue02d]")


class _Glob(NamedTuple):
    """A glob of a shell segment (_segment_globs)."""

    text: str
    crosses: bool  # its wildcards cross `/`: the pattern of a path test of find's, or a pathspec of git's
    tree: str | None  # for a pathspec, the checkout that holds all it can match; None for any other glob


@functools.lru_cache(maxsize=1024)
def _segment_globs(segment: str, cwd: str) -> tuple[_Glob, ...]:
    """The globs a shell segment holds, each as bash hands it on, in each of its _quote_readings, each extglob group
    read as a `*` and each brace expansion expanded: the pattern of each path test of find's and each pathspec of
    git's whole, and each path piece of every other word, or of the raw text where its quoting does not parse."""
    found: dict[_Glob, None] = {}
    for text in _quote_readings(segment):
        if not _GLOB_CHARS.search(text):
            continue
        words = list(_words(text)) or [_QUOTING.sub("", chunk) for chunk in text.split()]
        git = _git_word(words)
        pathspecs = frozenset(_git_pathspec_words(words, git)) if git is not None else frozenset()
        # Where something moves git's work tree or repository, what a pathspec can match is not known.
        moved = git is None or _GIT_MOVED.search(text) is not None or _git_folder(words, git, cwd) is None
        tree = None if moved else _checkout(cwd)
        for index, word in enumerate(words):
            crosses = index in pathspecs or (index > 0 and words[index - 1] in _FIND_PATH_TESTS)
            if index in pathspecs:
                word = _PATHSPEC_MAGIC.sub("", word, count=1)
            for spelling in dict.fromkeys((word, _EXTGLOB.sub("*", word))):
                for variant in _brace_variants(spelling):
                    for piece in (variant,) if crosses else _PATH_BREAK.split(variant):
                        if _GLOB_CHARS.search(piece):
                            own = tree if index in pathspecs and _GIT_STAR_MOVED not in piece else None
                            found[_Glob(piece, crosses, own)] = None
    return tuple(found)


def _spells_part(glob: str, names: list[str], folder: bool) -> bool:
    """Whether a glob's literal text, between two of its wildcards, holds the distinctive part of a kept path, given by
    its names: of a file, its name without its leading dot and its extension; of a folder (`folder`), its last two
    names, or its last one with a `/` beside it, as whole steps (`ucg-status/` holds no `ucg/`)."""
    runs = _WILDCARD.split(glob.replace("\\", ""))
    last = names[-1]
    if not folder:
        stem = last.lstrip(".").partition(".")[0]
        return any(stem in run for run in runs)
    name = re.escape(last)
    step = re.compile(rf"(?:^|/)(?:{name}/|{re.escape('/'.join(names[-2:]))}(?:/|$))|/{name}(?:/|$)")
    return any(step.search(run) for run in runs)


def _glob_ends(glob: str, names: list[str]) -> bool:
    """Whether a glob whose wildcards stop at `/` can match the last of a path's names, read past its last `..`: a
    `**`, and a part the guard cannot read (`~`, one that holds a `$` or a backquote), matches any run of them."""
    reached = {len(names)}
    for part in reversed([part for part in glob.split("/") if part not in ("", ".")]):
        if part == "..":
            break
        if _globstar(part) or part[0] == "~" or "$" in part or "`" in part:
            reached = set(range(max(reached) + 1))
        else:
            reached = {at - 1 for at in reached if at and _glob_matches_name(names[at - 1], part)}
        if not reached:
            return False
    return True


def _glob_enters(glob: str, names: list[str], folder: bool) -> bool:
    """Whether a glob whose wildcards cross `/` can match a path, given by its names, from any folder on the way to
    it, or, for a kept folder (`folder`), that path or one under it."""
    glob = re.sub(r"^(?:\.{1,2}/+)+", "", glob)
    if glob.startswith("~/"):
        glob = "*" + glob[1:]
    tails = ["/" + "/".join(names)] + ["/".join(names[at:]) for at in range(len(names))]
    stars = ("*", _PROGRAM_STAR, _GIT_STAR, _GIT_STAR_MOVED)
    for cut in range(1, len(glob) + 1) if folder else (len(glob),):
        # A kept folder is reached where the glob's text up to `cut` matches its path, and the rest can go on below it.
        goes_on = cut == len(glob) or glob[cut] in ("/", "?", *stars) or glob[cut - 1] in stars
        if goes_on and any(_glob_matches_name(tail, glob[:cut]) for tail in tails):
            return True
    return False


def _glob_spells(segment: str, cwd: str, paths: tuple[str, ...], folder: bool) -> str | None:
    """The glob of a shell segment that names a kept file, or (`folder`) a kept folder or what lies under it, as the
    section comment above reads one, the file or folder given by its path in each form (_roots); None when none does. A
    glob of bash's on a kept folder is left to _under."""
    for glob in _segment_globs(segment, cwd):
        if folder and not glob.crosses:
            continue
        for path in paths:
            if glob.tree is not None and not _in_work_tree(path, glob.tree):
                continue
            pattern, spelled = (text.replace(os.sep, "/") for text in (_fold(glob.text), path))
            if _FIND_ANY_CASE.search(segment):
                pattern, spelled = pattern.casefold(), spelled.casefold()
            names = [name for name in spelled.split("/") if name]
            if not names:
                continue
            if glob.crosses:
                if _spells_part(pattern, names, folder) and _glob_enters(pattern, names, folder):
                    return glob.text
            elif _spells_part(pattern.rpartition("/")[2], names, folder) and _glob_ends(pattern, names):
                return glob.text
    return None


# --- Heredoc bodies that are data ---------------------------------------------
# The latch and store rules split a command at its separators whatever the
# quoting, so a heredoc's body was read line by line as shell segments (issue
# #176): a report appended with `cat >> <file> <<'EOF'` from the latch's own
# folder was denied for a markdown line ending `row 6).**`, whose `.**` reads as
# a dot glob that matches the latch, and a table's `|` made the whole command
# count as piped. Bash hands a body to its command on standard input and, when
# the delimiter is quoted, runs none of it, so the two rules read a command
# without the bodies that are only data to it (_without_heredoc_data).
#
# Leaving text out is the direction that can let a call through, so the
# reading is narrow, and wherever it is unsure it keeps the whole command:
#   - A body is data only when its simple command is led by `cat` or `tee`
#     (_HEREDOC_SINKS), by bare name, after plain assignments that leave command
#     lookup alone, with no keyword, `{`, `!` or redirection in front. Any other
#     command may run what it reads (`bash`, `python3 -`, `xargs`,
#     `source /dev/stdin`, `git apply`, `ed`, `sqlite3`, a `while read` loop),
#     so its body is read as before.
#   - A sink with a `|` after it, before the next `;`, `&`, `&&`, `||` or the
#     end of its line, keeps its body: `cat <<'EOF' | sh` hands it to a shell,
#     and so does `cat <<'EOF' |` with `sh` on the line after the delimiter. A
#     `|` anywhere else in the command cannot reach the body.
#   - Nothing before a sink may change what `cat` or `tee` runs: no rebinding
#     _command_rebinds finds, and no assignment at all (_HEREDOC_ASSIGNS). The
#     body of a heredoc a known interpreter other than a shell runs
#     (_HEREDOC_INTERPRETER: `python3 - <<'EOF'`, `node <<'EOF'`) is left out
#     of that reading, but for what bash runs in an unquoted one: it runs in a
#     process of its own, so its `name=` lines change nothing here. It is
#     still read for the paths it names.
#     What follows the sink runs after it, unless a group, a subshell, a loop
#     or a function wraps it, and then a `|` or such a change anywhere in the
#     command keeps the body: `{ cat <<'EOF'; } | sh`, a loop that changes
#     PATH after the sink, and `f() {` with a later `f | sh` all reach it. A
#     `(` that opens no substitution or arithmetic, and `{`, `if`, `while`,
#     `until`, `for`, `select`, `function` or `coproc` where a word starts,
#     count as such a wrapper for every sink after them (_HEREDOC_COMPOUNDS).
#   - A `<(` or `>(` outside the bodies, even inside quotes, keeps every body.
#   - A quoted delimiter (`<<'EOF'`, `<<"EOF"`, `<<\EOF`) expands nothing in the
#     body. An unquoted one runs each `$(...)`, `$((...))`, `${...}`, `$[...]`
#     and backtick in it, so those stay in the reading, each read wide
#     (_heredoc_expansions).
#   - A `<<` counts only where bash reads one: outside quotes, comments and
#     arithmetic. One inside `[[ ]]`, `$(...)` or backticks keeps the whole
#     command, since bash ends a body inside a substitution at a line that only
#     starts with its delimiter (`EOF)`), and so does a `case`, whose patterns'
#     `)` the reading does not pair. A body ends at the first line equal to its
#     delimiter, leading tabs stripped for `<<-`, and several heredocs on one
#     line take consecutive bodies. In an unquoted body a line ending in a
#     backslash joins the next before bash compares it, so such a body keeps
#     the whole command too, and so does a body no delimiter line ends.
#   - A quote-aware second reading (_quoted_segments) must find the same
#     heredocs, in the same order, with the same delimiters.
# What follows a delimiter line is a command again, and is read as one. The
# claude-mem rule keeps reading every body: it denies `.claude-mem` anywhere in
# a call, by design. Accepted residual, the one stated for a script that names
# the store or the latch: a body written to a file that another command runs
# (a FIFO reader can start before the writer, so not only a later one).
_HEREDOC_SINKS = frozenset({"cat", "tee"})

# A heredoc operator and its delimiter word: a name, bare, quoted whole in
# single or double quotes, or behind a backslash, ended by a metacharacter. A
# word of any other shape keeps the whole command.
_HEREDOC_OPERATOR = re.compile(
    r"<<(?P<dash>-?)[ \t]*(?:'(?P<single>[A-Za-z_][A-Za-z0-9_]*)'"
    r"|\"(?P<double>[A-Za-z_][A-Za-z0-9_]*)\"|\\(?P<escaped>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<bare>[A-Za-z_][A-Za-z0-9_]*))(?![^ \t\n;&|()<>])"
)

# The head of a heredoc's simple command that makes its body data: plain
# assignments (no quote, expansion or operator in the value), then a sink by
# bare name, ended by a blank, a redirection or the command's end.
_HEREDOC_SINK = re.compile(
    r"[ \t]*((?:[A-Za-z_][A-Za-z0-9_]*=[^\s$`'\"\\(){};&|<>]*[ \t]+)*)"
    rf"(?:{'|'.join(sorted(_HEREDOC_SINKS))})(?![^ \t<>])"
)

# The head of a heredoc's simple command that hands its body to a known interpreter other than a shell: plain
# assignments, then the interpreter, by bare name or by a path, ended by a blank, a redirection or the command's end.
# Such a body runs in that interpreter, a process of its own, so nothing in it changes what this shell runs later:
# it is left out where the reading looks for such a change (_heredoc_lookup_changes), and still read for the paths
# it names.
_HEREDOC_INTERPRETER = re.compile(
    r"[ \t]*(?:[A-Za-z_][A-Za-z0-9_]*=[^\s$`'\"\\(){};&|<>]*[ \t]+)*(?:[^\s$`'\"\\(){};&|<>]*/)?"
    r"(?:(?:python|pypy|ipython)[0-9.]*|node|nodejs|deno|bun|ruby|perl|php|lua|luajit|Rscript)"
    r"(?![^ \t<>])"
)

# What ends a word where a keyword (`case`, `[[`, `]]`) can stand.
_HEREDOC_METACHARS = " \t\n;&|()<>"

# The keywords that open a group, a loop or a function, which can wrap a sink
# in a pipeline or run it again. A `(` counts too, wherever it stands, unless
# it opens a substitution or arithmetic (`$(`, `$((`, `((`).
_HEREDOC_COMPOUNDS = ("{", "if", "while", "until", "for", "select", "function", "coproc")

# What _command_rebinds still does not count (see _rebinding_text), because
# flagging it everywhere would over-deny the read and exemption paths: a plain
# `NAME=` or `NAME[...]=` anywhere, read quote-blind. The heredoc path is
# stricter than those, so it treats ANY such assignment before a sink as able
# to change what `cat` or `tee` runs, an argument such as `CC=gcc` included;
# one led by `-`, `.` or `/` (`--format=`, `user.name=`) cannot assign and does
# not. A `${...}` counts as it does there, where its operator assigns
# (`${x:=1}`), and here also where it holds such a `NAME=` (`${x:+a=b}`); a `=`
# after no name, or after one led by `-` (`${PWD#*=}`, `${x:-a=b}`), is text.
_HEREDOC_ASSIGNS = re.compile(r"(?<![A-Za-z0-9_./-])[A-Za-z_][A-Za-z0-9_]*(?:\[[^][]*\])?\+?=")


class _Unsure(Exception):
    """A command whose heredocs the reading cannot vouch for: it is read whole."""


class _Heredoc(NamedTuple):
    """One heredoc, as _HeredocScan finds it."""

    word: str  # its delimiter, `-` in front for `<<-`, as _quoted_heredoc_words reads it
    quoted: bool  # the delimiter was quoted, so bash expands nothing in the body
    head: str  # the simple command its operator sits in
    start: int  # where that simple command starts
    piped: bool  # a `|` follows that command in its pipeline
    body: int  # where its body starts
    close: int  # where its delimiter line starts
    end: int  # past its delimiter line


class _HeredocScan:
    """One pass over a command that finds its heredocs where bash does, or
    raises _Unsure. What it reads, and why, is in the section comment above."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.found: list[_Heredoc] = []
        # The operators read on the current line, each with the start and,
        # once read, the end of its simple command; their bodies start at the
        # next line.
        self.pending: list[dict] = []
        # Where the first group, subshell, loop or function opens, if any
        # does (_HEREDOC_COMPOUNDS).
        self.compound: int | None = None

    def run(self) -> list[_Heredoc]:
        self.command(0, None, True)
        return self.found

    def keyword(self, index: int, word: str) -> bool:
        end = index + len(word)
        return self.text.startswith(word, index) and (
            end == len(self.text) or self.text[end] in _HEREDOC_METACHARS
        )

    def command(self, index: int, closer: str | None, heredocs: bool) -> int:
        """Shell text from `index` to the `)` that closes it (`closer`), or to
        the end at the top; returns the index past it. `heredocs` is false in a
        substitution, where a `<<` keeps the whole command."""
        text = self.text
        size = len(text)
        start = index  # where the current simple command starts
        current: list[dict] = []
        # The operators read in the current pipeline, up to a `;`, `&`, `&&`,
        # `||` or the line's end: a `|` after one hands its command's output on.
        pipeline: list[dict] = []
        word_start = True
        in_test = False

        def end_command(at: int) -> None:
            for entry in current:
                entry["end"] = at
            current.clear()

        while index < size:
            char = text[index]
            if (
                word_start
                and self.compound is None
                and any(self.keyword(index, word) for word in _HEREDOC_COMPOUNDS)
            ):
                self.compound = index
            if char == "\\":
                index += 2  # an escaped character, a line continuation included
                word_start = False
            elif char == "#" and word_start:
                end = text.find("\n", index)
                index = size if end == -1 else end
            elif char == "'":
                index = self.single(index + 1)
                word_start = False
            elif text.startswith("$'", index):
                index = self.ansi_c(index + 2)
                word_start = False
            elif char == '"':
                index = self.double(index + 1)
                word_start = False
            elif char == "`":
                index = self.backtick(index + 1)
                word_start = False
            elif text.startswith("$((", index):
                index = self.arithmetic(index + 3)
                word_start = False
            elif text.startswith("$(", index):
                index = self.command(index + 2, ")", False)
                word_start = False
            elif text.startswith("${", index):
                index = self.braced(index + 2)
                word_start = False
            elif text.startswith(("$[", "<(", ">("), index):
                raise _Unsure
            elif word_start and text.startswith("((", index):
                index = self.arithmetic(index + 2)
                word_start = False
            elif word_start and self.keyword(index, "case"):
                raise _Unsure  # a pattern's `)` would close a `(` early
            elif word_start and self.keyword(index, "[["):
                in_test = True
                index += 2
            elif word_start and self.keyword(index, "]]"):
                in_test = False
                index += 2
            elif text.startswith("<<<", index):
                index += 3
                word_start = True
            elif text.startswith("<<", index):
                match = _HEREDOC_OPERATOR.match(text, index)
                if in_test or not heredocs or match is None:
                    raise _Unsure
                entry = {"match": match, "start": start, "end": None, "piped": False}
                self.pending.append(entry)
                current.append(entry)
                pipeline.append(entry)
                index = match.end()
                word_start = True
            elif char in "<>":
                index += 2 if text.startswith((">>", ">&", ">|", "<&", "<>"), index) else 1
                word_start = True
            elif text.startswith("&>", index):
                index += 3 if text.startswith("&>>", index) else 2
                word_start = True
            elif char == "|" and not text.startswith("||", index):
                end_command(index)
                for entry in pipeline:
                    entry["piped"] = True
                index += 2 if text.startswith("|&", index) else 1
                start = index
                word_start = True
            elif char in ";&|":
                end_command(index)
                pipeline.clear()
                index += 2 if text.startswith(("&&", "||"), index) else 1
                start = index
                word_start = True
            elif char == "(":
                if self.compound is None:
                    self.compound = index
                end_command(index)
                # A `(` glued to a word (an array, an extglob group, a function
                # name) opens no subshell, so no heredoc counts inside it.
                index = self.command(index + 1, ")", heredocs and word_start)
                start = index
                word_start = True
            elif char == ")":
                if closer is None:
                    raise _Unsure
                end_command(index)
                return index + 1
            elif char == "\n":
                if in_test:
                    raise _Unsure
                end_command(index)
                pipeline.clear()
                index = self.bodies(index + 1, heredocs)
                start = index
                word_start = True
            else:
                index += 1
                word_start = char in " \t"
        if closer is not None or self.pending:
            raise _Unsure  # an unclosed `(`, or an operator with no line after it
        end_command(size)
        return index

    def bodies(self, index: int, heredocs: bool) -> int:
        """The bodies of the operators on the line just ended, in order, from
        `index`; returns the index past the last delimiter line."""
        if not self.pending:
            return index
        if not heredocs:
            raise _Unsure
        text = self.text
        size = len(text)
        for entry in self.pending:
            match = entry["match"]
            if entry["end"] is None:
                raise _Unsure
            name = match["single"] or match["double"] or match["escaped"] or match["bare"]
            quoted = match["bare"] is None
            body = index
            while True:
                if index >= size:
                    raise _Unsure  # no delimiter line ends the body
                newline = text.find("\n", index)
                line_end = size if newline == -1 else newline
                line = text[index:line_end]
                if (line.lstrip("\t") if match["dash"] else line) == name:
                    break
                if not quoted and line.endswith("\\"):
                    raise _Unsure  # bash joins it to the next line first
                index = line_end + 1
            after = min(line_end + 1, size)
            head = text[entry["start"] : entry["end"]]
            self.found.append(
                _Heredoc(match["dash"] + name, quoted, head, entry["start"], entry["piped"], body, index, after)
            )
            index = after
        self.pending.clear()
        return index

    def single(self, index: int) -> int:
        end = self.text.find("'", index)
        if end == -1 or (self.pending and "\n" in self.text[index:end]):
            raise _Unsure
        return end + 1

    def ansi_c(self, index: int) -> int:
        text = self.text
        while index < len(text):
            if text[index] == "\\":
                index += 2
                continue
            if text[index] == "'":
                return index + 1
            if text[index] == "\n" and self.pending:
                raise _Unsure
            index += 1
        raise _Unsure

    def double(self, index: int) -> int:
        """A double-quoted string from past its opening quote, the
        substitutions in it read as bash reads them."""
        text = self.text
        while index < len(text):
            char = text[index]
            if char == "\\":
                index += 2
            elif char == '"':
                return index + 1
            elif char == "`":
                index = self.backtick(index + 1)
            elif text.startswith("$((", index):
                index = self.arithmetic(index + 3)
            elif text.startswith("$(", index):
                index = self.command(index + 2, ")", False)
            elif text.startswith("${", index):
                index = self.braced(index + 2)
            elif text.startswith("$[", index) or (char == "\n" and self.pending):
                raise _Unsure
            else:
                index += 1
        raise _Unsure

    def backtick(self, index: int) -> int:
        """Old-style substitution, which bash ends at the first backtick no
        backslash escapes; a `<<` in it keeps the whole command."""
        text = self.text
        start = index
        while index < len(text):
            if text[index] == "\\":
                index += 2
            elif text[index] == "`":
                inner = text[start:index]
                if "<<" in inner or (self.pending and "\n" in inner):
                    raise _Unsure
                return index + 1
            else:
                index += 1
        raise _Unsure

    def arithmetic(self, index: int) -> int:
        """Arithmetic, `$((...))` or `((...))`, up to its `))`, where a `<<` is
        a shift. One that spans lines, holds a quote or a backslash, or does
        not close as arithmetic keeps the whole command."""
        text = self.text
        depth = 0
        while index < len(text):
            char = text[index]
            if char in "\n'\"`\\" or text.startswith("$[", index):
                raise _Unsure
            if text.startswith("$((", index):
                index = self.arithmetic(index + 3)
                continue
            if text.startswith("$(", index):
                index = self.command(index + 2, ")", False)
                continue
            if text.startswith("${", index):
                index = self.braced(index + 2)
                continue
            if char == "(":
                depth += 1
            elif char == ")":
                if depth:
                    depth -= 1
                elif text.startswith("))", index):
                    return index + 2
                else:
                    raise _Unsure
            index += 1
        raise _Unsure

    def braced(self, index: int) -> int:
        """A `${...}` from past its `{`, up to its `}`; one that quotes,
        substitutes or spans lines keeps the whole command."""
        text = self.text
        depth = 1
        while index < len(text):
            char = text[index]
            if char in "\n'\"`\\" or text.startswith(("$(", "$["), index):
                raise _Unsure
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if not depth:
                    return index + 1
            index += 1
        raise _Unsure


def _heredoc_lookup_changes(text: str) -> bool:
    """True when the text can change what a later `cat` or `tee` runs: what
    _command_rebinds finds, and any assignment it can miss (_HEREDOC_ASSIGNS)."""
    return _command_rebinds(text) or _HEREDOC_ASSIGNS.search(text) is not None


def _heredoc_sink(head: str) -> bool:
    """True when a heredoc's simple command hands its body to a command that
    only reads it as data (_HEREDOC_SINK), after no assignment that changes
    command lookup or what the command loads."""
    match = _HEREDOC_SINK.match(head)
    if match is None:
        return False
    return not any(_EXEMPT_UNSAFE_ASSIGNMENT.match(word) for word in match.group(1).split())


def _heredoc_expansions(body: str) -> list[str]:
    """What bash runs in an unquoted heredoc body: each backtick span, up to
    the first backtick no backslash escapes, and each `$(`, `${` or `$[` from
    its opener up to the body's last `)`, `}` or `]`, which holds its real
    closer whatever nests in it. Quotes mean nothing in a body, so none is
    read as one."""
    spans: list[str] = []
    index = 0
    size = len(body)
    while index < size:
        char = body[index]
        if char == "\\":
            index += 2
        elif char == "`":
            end = index + 1
            while end < size and body[end] != "`":
                end += 2 if body[end] == "\\" else 1
            spans.append(body[index : end + 1])
            index = end + 1
        elif char == "$" and body[index + 1 : index + 2] in ("(", "{", "["):
            closer = body.rfind({"(": ")", "{": "}", "[": "]"}[body[index + 1]])
            end = closer + 1 if closer > index + 1 else size
            spans.append(body[index:end])
            index = end
        else:
            index += 1
    return spans


def _quoted_heredoc_words(text: str) -> list[str]:
    """The delimiter after each `<<` the quote-aware reading finds, in order,
    `-` in front for `<<-`; none when the text does not lex."""
    words: list[str] = []
    for tokens in _quoted_segments(text):
        for index, token in enumerate(tokens):
            if token != "<<":
                continue
            after = tokens[index + 1 : index + 3]
            if after[:1] == ["-"] and len(after) == 2:
                words.append("-" + after[1])
            else:
                words.append(after[0] if after else "")
    return words


def _cut(text: str, cuts: list[tuple[int, int, str]]) -> str:
    """The text with each (start, end) span, in order, replaced by its string."""
    out: list[str] = []
    index = 0
    for start, end, kept in cuts:
        out.append(text[index:start])
        out.append(kept)
        index = end
    out.append(text[index:])
    return "".join(out)


def _body_cuts(text: str, cuts: tuple[tuple[int, int, str], ...]) -> list[tuple[int, int, str]]:
    """The cuts of _heredoc_data_cuts with each delimiter line kept: each runs from its body's start to where its
    delimiter line starts, so the text it leaves still reads as heredocs (_shell_structure), each body data cut."""
    out: list[tuple[int, int, str]] = []
    for start, end, kept in cuts:
        close = start + text[start:end].rstrip("\n").rfind("\n") + 1
        out.append((start, close, kept if not kept or kept.endswith("\n") else kept + "\n"))
    return out


@functools.lru_cache(maxsize=64)
def _without_heredoc_data(command: str) -> str:
    """The command as the latch and store rules read it: each heredoc body bash
    only hands to `cat` or `tee` as data left out, with its delimiter line, and
    of an unquoted one only what bash runs in it kept, a line each. Any other
    body is kept, and the command is kept as it is wherever the reading is
    unsure (see the section comment above)."""
    return _cut(command, list(_heredoc_data_cuts(command)))


@functools.lru_cache(maxsize=64)
def _heredoc_data_cuts(command: str) -> tuple[tuple[int, int, str], ...]:
    """The cuts _without_heredoc_data makes, in order: where each body it leaves out starts and ends, past its
    delimiter line, and what it keeps of it; none where it keeps the command as it is."""
    if "<<" not in command:
        return ()
    scan = _HeredocScan(command)
    try:
        heredocs = scan.run()
    except (_Unsure, RecursionError):  # a substitution nested past the stack is unsure too
        return ()
    if not heredocs:
        return ()
    bodies = [(heredoc.body, heredoc.end, "") for heredoc in heredocs]
    skeleton = _cut(command, bodies)
    if (
        "<(" in skeleton
        or ">(" in skeleton
        or _quoted_heredoc_words(skeleton) != [heredoc.word for heredoc in heredocs]
    ):
        return ()
    cuts: list[tuple[int, int, str]] = []
    # A lookup change before a sink, in the already-data-cut prefix, keeps its
    # body. A sink's simple command starts at a top-level boundary (a `<<`
    # inside `[[ ]]`, `(( ))`, `${...}`, a substitution or a `(` raises _Unsure
    # or opens a compound, so no boundary here sits inside one), and no
    # rebinding shape spans such a boundary. So each sink's prefix extends the
    # last one's, and once something before a sink changes lookup so does every
    # later prefix: carry a flag and read only the text added since the last
    # check, which keeps the whole pass linear in the command's length.
    lookup_changed = False
    checked = 0
    # The bodies a known interpreter other than a shell runs (_HEREDOC_INTERPRETER), each left out where a change of
    # lookup is looked for, but for what bash runs in it where its delimiter is unquoted.
    interpreted = [
        (heredoc.body, heredoc.end, _heredoc_kept(command, heredoc))
        for heredoc in heredocs
        if _HEREDOC_INTERPRETER.match(heredoc.head)
    ]
    for heredoc in heredocs:
        if not _heredoc_sink(heredoc.head):
            continue
        if heredoc.piped:
            continue
        if scan.compound is not None and scan.compound < heredoc.start:
            # A group, subshell, loop or function may wrap the sink, so what
            # follows it can reach it too.
            if _PIPE.search(skeleton) or _heredoc_lookup_changes(skeleton):
                continue
        else:
            # Only the bodies already left out as data leave this text: any
            # other body may run in this shell before the sink does. Read the
            # slice added since the last check (checked..start), with the data
            # bodies cut in that slice left out, and keep the running flag.
            if not lookup_changed and heredoc.start > checked:
                delta = _cut(
                    command[checked : heredoc.start],
                    [
                        (s - checked, e - checked, k)
                        for s, e, k in sorted(cuts + interpreted)
                        if checked <= s and e <= heredoc.start
                    ],
                )
                lookup_changed = _heredoc_lookup_changes(delta)
                checked = heredoc.start
            if lookup_changed:
                continue
        kept = ""
        if not heredoc.quoted:
            spans = _heredoc_expansions(command[heredoc.body : heredoc.close])
            kept = "".join(f"{span}\n" for span in spans)
        cuts.append((heredoc.body, heredoc.end, kept))
    return tuple(cuts)


def _heredoc_kept(command: str, heredoc: _Heredoc) -> str:
    """What stays of a heredoc's body where the body is left out: nothing for a quoted delimiter, and for an unquoted
    one what bash runs in it (_heredoc_expansions), a line each."""
    if heredoc.quoted:
        return ""
    return "".join(f"{span}\n" for span in _heredoc_expansions(command[heredoc.body : heredoc.close]))


def _store_segment(
    command: str,
    roots: tuple[str, ...],
    cwd: str,
    homes: list[str],
    *,
    exempt: bool = True,
    unnamed: bool = False,
    name: str | None = None,
    data: bool = False,
    depth: int = _PAYLOAD_DEPTH,
    read: set[tuple[str, int]] | None = None,
) -> str | None:
    """The first shell segment that names a root and is not let through.

    With `exempt` false (the claude-mem folder) no segment is exempt. A
    command that can rebind `uv` or `python` (_command_rebinds) exempts none
    of its segments either. With `unnamed` true (the latch), a segment that
    no command bash runs names the root in is let through as well
    (_named_by_bash). With a `name` (the latch's file name), a segment that
    holds that name on its own (_names_file_name) counts as naming the root,
    and so, with or without one, does a glob that spells its name
    (_glob_spells).
    With `data` true (the latch and the store), the command is read without
    the heredoc bodies bash only hands to `cat` or `tee`
    (_without_heredoc_data), by every check here: bash runs none of that
    text, so it can neither name a root nor rebind, pipe or change folder.
    The command is read as written and with each backslash-newline pair taken
    out where bash takes it out before it splits words (_joined_lines); a
    segment either reading finds counts. Where the command may hand text to
    a shell (_hands_text_to_a_shell), each word is read as that shell reads it
    too (_inner_words). Then each simple command of the whole command, as the
    lexer reads it (_whole_simple_commands), counts as a segment, and the text
    a shell runs in the command (_shell_payloads) is read so in turn, `depth`
    levels down, none of its segments exempt; where the guard cannot read the
    words a shell is handed (_unread_hand_off), the command is refused, as a
    _Segment marked unread. `read` holds each text already read, with its
    `depth`, and nothing found in it: a text several others hold (a nested
    `$(...)`) is read once a level.
    """
    read = set() if read is None else read
    if (command, depth) in read:
        return None
    read.add((command, depth))
    home_key = tuple(homes)

    def names(segment: str) -> bool:
        return (
            _bash_names(segment, roots, cwd, home_key, 0, inner)
            or bool(name and _names_file_name(segment, name))
            or _glob_spells(segment, cwd, roots, folder=name is None) is not None
        )

    inner = False
    rebinds = None

    def exempted(segment: str) -> bool:
        nonlocal rebinds
        if rebinds is None:
            rebinds = _command_rebinds(command) or _lexed_command_rebinds(reading)
        return exempt and not rebinds and _exempt_segment(segment, cwd, command)

    whole = command
    for reading in dict.fromkeys((command, _joined_lines(command))):
        cuts = list(_heredoc_data_cuts(reading)) if data else []
        command = _cut(reading, cuts)
        inner = _hands_text_to_a_shell(command)
        rebinds = None
        for separators in _STORE_SEPARATOR_SETS:
            for start, segment in _split_at(separators, command):
                if not names(segment) or exempted(segment):
                    continue
                if unnamed:
                    first, last = _heredoc_span(cuts, start, start + len(segment))
                    why = _named_by_bash(reading, first, last, names)
                    if why is None:
                        continue
                    return _Segment(segment, why)
                return segment
        for segment, why in _whole_simple_commands(reading, command, lambda text: text):
            if names(segment) and not exempted(segment):
                return _Segment(segment, why)
    # The text a shell runs is found in each reading of the command as given, its data bodies cut with their
    # delimiter lines kept (_body_cuts), so _shell_structure still reads its heredocs.
    for reading in dict.fromkeys((whole, _joined_lines(whole))):
        text = _cut(reading, _body_cuts(reading, _heredoc_data_cuts(reading))) if data else reading
        unread = _unread_hand_off(text, depth)
        if unread:
            return _Segment(text, unread, unread=True)
        for payload in _payloads_below(text, depth):
            found = _store_segment(
                payload, roots, cwd, homes, exempt=False, unnamed=unnamed, name=name, data=data, depth=depth - 1, read=read
            )
            if found is not None:
                return found
    return None


class _Segment(str):
    """A segment a rule refuses, with why where it is more than that a command bash runs names what the rule keeps
    (_named_by_bash), for the deny to say, and whether it is refused for words the guard cannot read
    (_unread_hand_off) rather than for a name."""

    why: str
    unread: bool

    def __new__(cls, text: str, why: str, unread: bool = False) -> "_Segment":
        segment = super().__new__(cls, text)
        segment.why = why
        segment.unread = unread
        return segment


def _input_names(
    key: str,
    value: str,
    tool_input: dict,
    roots: tuple[str, ...],
    cwd: str,
    homes: list[str],
    *,
    exempt: bool,
    unnamed: bool = False,
    name: str | None = None,
    data: bool = False,
) -> str | None:
    """What in one input names a root: the Bash segment, or the file-tool
    value; None when nothing does. `unnamed` lets a Bash segment through
    where no command bash runs names the root, and `name` matches a Bash
    segment on the file name alone too (both for the latch rule), and `data`
    reads a Bash command without the heredoc bodies that are only data (the
    latch and store rules); a file tool is matched on its value alone."""
    if key == "command":
        return _store_segment(
            value, roots, cwd, homes, exempt=exempt, unnamed=unnamed, name=name, data=data
        )
    bases = [cwd]
    own_path = tool_input.get("path")
    if key in _PATTERN_KEYS and isinstance(own_path, str) and own_path:
        bases.append(os.path.join(cwd, os.path.expanduser(own_path)))
    return value if _names_store(value, roots, bases, homes, cwd, whole=True) else None


def _tool_inputs(tool_name: object, tool_input: dict) -> list[tuple[str, str]]:
    """(key, value) for every non-empty string input the gate reads."""
    if tool_name == "Bash":
        keys: tuple[str, ...] = ("command",)
    elif isinstance(tool_name, str) and tool_name in _TOOL_EXTRA_KEYS:
        keys = _PATH_KEYS + _TOOL_EXTRA_KEYS[tool_name]
    else:
        return []
    out: list[tuple[str, str]] = []
    for key in keys:
        value = tool_input.get(key)
        if isinstance(value, str) and value:
            out.append((key, value))
    return out


def _event_cwd(event: dict) -> str:
    cwd = event.get("cwd")
    return cwd if isinstance(cwd, str) and cwd else os.getcwd()


def _shown(segment: str) -> str:
    """A denied segment as its deny reason quotes it, cut to _SEGMENT_SHOWN."""
    text = segment.strip()
    if len(text) > _SEGMENT_SHOWN:
        text = text[:_SEGMENT_SHOWN] + "..."
    return repr(text)


def _latch_deny(state_path: Path, what: str) -> NoReturn:
    """Deny for a reason the latch causes. The reason names the latch and ends
    with a note for the person, not the model (AC-33): a latch a run left
    behind is theirs to delete by hand, and the model must not try to remove
    it, which the latch-path rule denies anyway."""
    _deny(
        f"Cross-Session Recall guard: {what} The run latch {state_path} is "
        "present, and a present latch counts as a live UltraCode-Goal run, "
        "whatever its version or colour. For the user: if no UltraCode-Goal "
        "run is active, a run ended without removing this latch. Delete "
        f"{state_path} by hand. The model must not try to remove it itself."
    )


# The way to read what a rule keeps, as a deny names it: the tools the guard leaves alone.
_READ_WAY = (
    "read it with the Read tool, or list it with the Glob tool; the guard leaves those alone, as it leaves the Grep "
    "tool"
)


def _message_way(what: str) -> str:
    """The way out a deny names for a command that only carries text naming `what`, as a session's own commit and
    pull-request forms carry a message (`git commit -m "$(cat <<'EOF' ...)"`, `gh pr create --body ...`)."""
    return (
        f"Where the command only carries text that names {what} (a commit message, a pull request's body), write "
        "that text with the Write tool and pass the file (`git commit -F <file>`, `gh pr create --body-file <file>`)."
    )


def _latch_rule_text() -> str:
    """The one rule a latch-path deny states: the model may read the latch,
    never change it, and how to read it. It gives no recipe for changing the
    latch: the run's own steps already carry the one call that may, and a
    deny is no cue to make it."""
    return (
        "While a run latch is present, the model's tool calls may read it but "
        "not change it, by its path or by its file name, and a Bash or Monitor "
        "command that names it is refused, a read included, since the guard "
        "cannot tell from a command's text all that bash does with a path it "
        f"names. To read it, {_READ_WAY}."
    )


def _store_rule_text() -> str:
    """The one rule a store deny states: what may reach the store. On a
    repository where the kernel start form is in force, that form, with the
    start path and the two scripts' paths as `shlex.quote` writes them, each ASCII digit right after a character
    past ASCII spelled (_quoted)."""
    start = _kernel_start()
    if start is not None:
        return (
            "While a run latch is present, only this skill's recall scripts "
            "reach the store, in the kernel start form: "
            f"{_quoted(start)} -I -S -B followed directly by "
            f"{_quoted(os.path.join(_scripts_dir(), _RECALL_SCRIPTS[0]))} or "
            f"{_quoted(os.path.join(_scripts_dir(), _RECALL_SCRIPTS[1]))}, "
            "as a shell segment of its own, with no redirection, command "
            "substitution or wrapper, in a command that changes nothing about "
            "the environment or about what a command name resolves to."
        )
    return (
        "While a run latch is present, only this skill's recall scripts reach "
        "the store: `uv run`, `python`, `python3` or `python3.N` followed "
        f"directly by {os.path.join(_scripts_dir(), _RECALL_SCRIPTS[0])} or "
        f"{os.path.join(_scripts_dir(), _RECALL_SCRIPTS[1])}, as a shell segment "
        "of its own, with no redirection, command substitution or wrapper, in a "
        "command that changes nothing about the environment or about what `uv` "
        "and `python` resolve to."
    )


_CLAUDE_MEM_REFUSED = (
    "UltraCode-Goal no longer uses claude-mem, so while a run latch is present "
    "every claude-mem call is denied."
)


def _latch_path_gate(event: dict, state_path: Path) -> None:
    """The latch-path rule: the deny of a call that names the latch `state_path`, the own checkout's or another run's
    (_latches_beside), and may change it; returns when it does not apply."""
    # Decision 11, whatever the latch holds: a call that names the latch and
    # may change it. Read, Grep and Glob only read, so they are not looked at;
    # a Bash segment that names it is refused, a read included, but where no
    # command bash runs names it, and a heredoc body that is only data to its
    # command is not read.
    tool_name, tool_input = event.get("tool_name"), event.get("tool_input")
    if tool_name in _LATCH_CHANGING_TOOLS and isinstance(tool_input, dict):
        cwd, homes = _event_cwd(event), _home_dirs()
        latch_roots = _roots(str(state_path))
        for key, value in _tool_inputs(tool_name, tool_input):
            found = _input_names(
                key,
                value,
                tool_input,
                latch_roots,
                cwd,
                homes,
                exempt=True,
                unnamed=True,
                name=state_path.name,
                data=True,
            )
            if found is None:
                continue
            if key == "command":
                if getattr(found, "unread", False):
                    _latch_deny(
                        state_path,
                        f"refusing a Bash command, because {found.why}: whether it changes the run latch cannot be "
                        f"told. The way out: run the text a shell is to run as a command of its own, with its quotes "
                        f"closed. {_message_way('the run latch')} {_latch_rule_text()}",
                    )
                why = f" It is refused because {found.why}." if isinstance(found, _Segment) and found.why else ""
                _latch_deny(
                    state_path,
                    f"refusing a Bash command whose segment {_shown(found)} names "
                    f"the run latch and may change it.{why} {_latch_rule_text()} {_message_way('the run latch')}",
                )
            _latch_deny(
                state_path,
                f"refusing a {tool_name} call whose {key} names the run latch. "
                f"{_latch_rule_text()}",
            )


def _latch_gate(event: dict, state_path: Path) -> None:
    """The denies a present latch causes; returns when none applies."""
    tool_name = event.get("tool_name")
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict):
        tool_input = {}

    # 1) claude-mem MCP calls, every name form, whatever the latch says, an MCP
    # resource read or listing on a claude-mem server, and a listing that
    # names no server, which lists claude-mem's resources too.
    if _is_claude_mem_tool(tool_name):
        _latch_deny(
            state_path,
            f"refusing the claude-mem MCP call {tool_name}. {_CLAUDE_MEM_REFUSED}",
        )
    server = _claude_mem_resource_server(tool_name, tool_input)
    if server is not None:
        _latch_deny(
            state_path,
            f"refusing a {tool_name} call on the claude-mem MCP server {server}. "
            f"{_CLAUDE_MEM_REFUSED}",
        )
    if tool_name == _MCP_LIST_RESOURCES and not tool_input.get("server"):
        _latch_deny(
            state_path,
            f"refusing a {tool_name} call that names no server: it lists every "
            "server's resources, claude-mem's included. Name the server whose "
            f"resources you need. {_CLAUDE_MEM_REFUSED}",
        )

    inputs = _tool_inputs(tool_name, tool_input)
    cwd = _event_cwd(event)
    homes = _home_dirs()

    # 2) Reach into claude-mem's own files, through every inspected input: the
    # folder's name anywhere, or a path, glob or brace expansion that reaches
    # it under a home. A heredoc body is read too, data or not.
    mem_roots = _claude_mem_roots(homes)
    for key, value in inputs:
        found = None if _mentions_claude_mem(value) else _input_names(
            key, value, tool_input, mem_roots, cwd, homes, exempt=False
        )
        # A command whose words the guard cannot read is the latch rule's to refuse, below, in its own words.
        if _mentions_claude_mem(value) or (found is not None and not getattr(found, "unread", False)):
            _latch_deny(
                state_path,
                f"refusing a {tool_name} call whose {key} reaches into "
                "'.claude-mem'. While a run latch is present, nothing reads or "
                "writes claude-mem's files." + (f" {_message_way('`.claude-mem`')}" if key == "command" else ""),
            )

    # 3) The latch-path rule.
    _latch_path_gate(event, state_path)

    # 4) The store-path rule, for a latch that names a usable store. A latch
    # with none (a v1 latch, an unset store, an unreadable latch) has no path
    # to match, so it denies only through 1) to 3). A heredoc body that is
    # only data to its command is not read, as for the latch.
    store = _latch_view(_read_latch(state_path))["store"]
    if store is None:
        return
    roots = _roots(store)
    for key, value in inputs:
        found = _input_names(key, value, tool_input, roots, cwd, homes, exempt=True, data=True)
        if found is None:
            continue
        if key == "command":
            if getattr(found, "unread", False):
                _latch_deny(
                    state_path,
                    f"refusing a Bash command, because {found.why}: whether it reaches the recall store {store} "
                    f"cannot be told. The way out: run the text a shell is to run as a command of its own, with its "
                    f"quotes closed. {_message_way('the recall store')} {_store_rule_text()}",
                )
            _latch_deny(
                state_path,
                f"refusing a Bash command whose segment {_shown(found)} names the "
                f"recall store {store}. {_store_rule_text()} {_message_way('the recall store')}",
            )
        _latch_deny(
            state_path,
            f"refusing a {tool_name} call whose {key} names the recall store "
            f"{store}. {_store_rule_text()}",
        )


def _latches_beside(state_path: Path) -> list[Path]:
    """The latch of each checkout a run of the current segment was launched in, as its launch entry in the run-history chain
    names it, but for `state_path`, the latch the calling session is held to: each in the implementation-artifacts folder
    the segment record holds, at its place there. None in 8.0.0's command form, on a repository no launch pinned, and
    where the chain does not read."""
    common_dir = _pinned_common_dir()
    record = None if common_dir is None else _current_record(common_dir)
    if record is None:
        return []
    chain = _run_log("run-history", common_dir) or []
    checkouts = dict.fromkeys(str(entry.get("checkout")) for entry in _launches(chain) if entry.get("segment") == record.parent.name)
    held = [workflow_values(_record_entries(common_dir), checkout) for checkout in checkouts]
    latches = [_mem_state_path(_recorded_folder(values, "implementation_artifacts")) for values in held]
    return [latch for latch in dict.fromkeys(latches) if latch is not None and latch != state_path]


def _mem_gate(event: dict, impl: Path | None) -> None:
    """Apply the Cross-Session Recall gate for ALL tool names.

    Runs before any Bash-only git logic and re-reads the latch per call. With
    no latch (no active run) it returns: the user's own claude-mem usage
    outside a run is never touched. The latch of another checkout that a run
    of the segment was launched in (_latches_beside) is kept from a change
    alone: it holds no session but its own run's to the rest.
    """
    state_path = _mem_state_path(impl)
    if state_path is None:
        # Cannot locate impl-artifacts (no cwd in the event, env unset): the
        # run state is UNKNOWABLE, not provably absent. Uncertain implies deny
        # for claude-mem calls; everything else passes through untouched.
        if _is_claude_mem_tool(event.get("tool_name")) and _kernel_values() is not None:
            _deny(
                "Cross-Session Recall guard: cannot locate impl-artifacts, "
                f"because the segment record {_values_record()}, which the "
                "guard armed in the kernel start form takes the "
                "implementation-artifacts folder from, holds none, so whether a "
                "run latch is present cannot be told, and this claude-mem MCP "
                "call is refused (failing closed). A segment launch records the "
                "folder from preflight's `--workflow-values` "
                "(`implementation_artifacts`). Add no environment assignment to "
                "the guard's hook command: in the kernel start form the guard "
                "reads none."
            )
        if _is_claude_mem_tool(event.get("tool_name")):
            _deny(
                "Cross-Session Recall guard: cannot locate impl-artifacts "
                "(event carries no cwd and ULTRACODE_IMPL_ARTIFACTS is unset), "
                "so whether a run latch is present cannot be told, and this "
                "claude-mem MCP call is refused (failing closed). Set "
                "ULTRACODE_IMPL_ARTIFACTS on the hook command to restore latch "
                "resolution."
            )
        return
    _held_to(event, state_path, _latch_gate)
    if event.get("tool_name") in _LATCH_CHANGING_TOOLS:
        for latch in _latches_beside(state_path):
            _held_to(event, latch, _latch_path_gate)


def _held_to(event: dict, state_path: Path, gate: Callable[[dict, Path], None]) -> None:
    """Apply `gate`, the rules of the latch `state_path`, to the call `event`, failing closed."""
    # No latch -> no active UCG run -> nothing to gate.
    if not _latch_present(state_path):
        return
    try:
        gate(event, state_path)
    except _TooManyLookups:
        _latch_deny(
            state_path,
            f"refusing this {event.get('tool_name')} call, because it names a "
            f"path longer than {_MAX_RESOLVED:,} characters whose symlinks keep "
            "it short (a run of links to `.`, say), so resolving it takes more "
            f"than {_MAX_LONG_LOOKUPS:,} lookups and could outlast the hook's "
            "timeout: whether the path reaches the recall store or claude-mem's "
            "files cannot be told, and the call is refused (failing closed). "
            "Spell the path without the repeated links.",
        )
    except Exception as exc:  # noqa: BLE001  fail closed on the unforeseen
        # A crash would exit non-zero, which the client reads as no decision,
        # letting the call through. A present latch means deny instead.
        _latch_deny(
            state_path,
            f"could not evaluate this {event.get('tool_name')} call against the "
            f"run latch ({type(exc).__name__}), so it is refused (failing closed).",
        )


# --- Kernel start form ------------------------------------------------------------
# On a repository a segment launch pinned, with the guard armed there in the
# kernel start form (_kernel_start), a Bash command runs a top-level kernel
# script only as one simple command: the recorded start path, `-I -S -B`, the
# script's path in this skill's scripts folder, then its arguments
# (_exact_kernel_call). Any other command that runs one is refused under the
# kernel-form rule, and one that runs a script under scripts/hooks/ is refused
# under the hook-script rule, whatever its form.
#
# Whether a command runs a script is read by name, toward the deny
# (_scripts_run): a command runs one when a segment's command word names it, or
# when the command names it anywhere (an assignment, an argument, a payload, a
# substitution, the text a pipe or a file hands on) and a segment's command
# word is a runner: an interpreter (_INTERPRETER_HEAD), `uv` and the other
# runners and wrappers (_RUNNER_HEADS), a shell, `find` with `-exec`, a script
# file (_SCRIPT_HEAD), or a word the reading cannot name (a path, a variable, a
# substitution or a glob). Of these `npm`, `pnpm`, `yarn` and `bun run` run only
# what their own simple command names, the text it hands to a shell (`npm exec
# -c`) read as a command of its own, so `git add gate_eval.py && npm test` runs
# no script (_package_runner). A word names a script when the last step of a piece
# of it (_PATH_BREAK, after each brace expansion) is the script's file name,
# any case; a glob step does when it matches that name in a folder that could
# be the script's own (no folder, `.`, `..`, an expansion, or a name matching
# that folder's); and, in a runner's segment, the module a `-m` names does, by
# its last dotted part. A glob character or a brace bash does not expand (in
# quotes, after a backslash, or in a heredoc body no shell runs) is text, so a
# regular expression in quotes (`grep "^[A-Z_]* ="`), a product in a one-liner
# (`python3 -c 'print(2 * 3)'`) or a long quoted text holding `{name}` names no
# script (_glob_chars_as_text). A glob counts as bash forms it, from a whole
# word, or its part after the last `/` (_named). The
# command is read as written, without the heredoc bodies only `cat` or `tee`
# read (_heredoc_data_cuts), as _lexable gives it, with each extglob group
# read as a `*`, and with each `$'...'` decoded, each of these also with every
# backslash-newline pair bash takes out gone (_joined_lines), and with every
# such pair gone whatever the quotes, since an apostrophe in a comment opens no
# quote, so a name split over two lines counts; each reading is cut into
# segments quote-aware, and only where no reading's quoting parses, quote-blind.
# A segment's command word counts in those segments, and in the text a shell
# runs in the command (_shell_payloads: a substitution's body, and each word of
# a command that may hand text to a shell), read the same way a few levels down,
# where quote-blind pieces count too, but for a piece that starts inside quotes.
# Each way of reading can only add a script run, never take one away.
_KERNEL_FORM_RULE = "G-kernel-form-02"
_HOOK_SCRIPT_RULE = "G-kernel-form-03"
_HANDOFF_RULE = "G-kernel-form-04"
_KERNEL_START_FLAGS = ("-I", "-S", "-B")

# The command words that run what their arguments name.
_RUNNER_HEADS = frozenset(
    {
        *_EXEC_WRAPPERS,
        *("uv", "uvx", "pipx", "pdm", "poetry", "hatch", "rye", "pixi", "conda", "mamba", "micromamba", "npx"),
        *("eval", "source", ".", "xargs", "parallel", "watch", "flock", "chrt", "taskset", "strace", "ltrace"),
        *("prlimit", "setpriv", "numactl", "cgexec", "runcon", "sg", "valgrind", "systemd-run", "xvfb-run"),
        *("dbus-run-session", "faketime", "fakeroot", "unbuffer", "pkexec", "catchsegv", "bunx", "pnpx", "npm", "pnpm"),
        *("yarn",),
        *("script", "su", "runuser", "unshare", "chroot", "nsenter", "busybox", "firejail", "bwrap", "ssh"),
        *("sh", "bash", "zsh", "dash", "ksh", "mksh", "ash", "fish", "csh", "tcsh", "pwsh"),
        *("perl", "ruby", "node", "deno", "bun", "php", "lua", "tclsh", "expect"),
        *("awk", "gawk", "mawk", "nawk"),
    }
)
# Those of them that run a package's scripts, `bun` where its first argument is `run`: what such a command runs, its own
# words and its `-c` text name, so it makes no word of another command count (_package_runner).
_PACKAGE_HEADS = frozenset({"npm", "pnpm", "yarn"})
_INTERPRETER_HEAD = re.compile(r"(?:python|pypy|ipython|py)[0-9.]*[a-z]?(?:\.exe)?")
# The endings of a command word that is a script file, run by its path or its name.
_SCRIPT_HEAD = (".py", ".pyw", ".pyz", ".pyc", ".sh", ".bash")
# The characters of a command word the reading cannot name: a path, a variable, a substitution or a glob (a `[`
# opens one only with a `]` after it, so the test command `[` is no runner).
_OPAQUE_HEAD = "/$`*?"
# A brace list or sequence in a command word, whose command bash finds only as it expands it (`{python3,} x.py`).
_BRACE_LIST = re.compile(r"\{[^{}]*(?:,|\.\.)[^{}]*\}")
# The longest file name a folder holds: a glob longer than that is read as one that matches any name, so the cost
# of matching it stays bounded.
_NAME_MAX = 255
_FIND_RUNS = frozenset({"-exec", "-execdir", "-ok", "-okdir"})
# Python's `-m`, alone, ending a cluster (`-Im`) or glued to its module, and uv's `--module`.
_MODULE_OPTION = re.compile(r"(?:-[A-Za-z]*m|--module=?)(.*)")
# Where the quote-blind reading cuts a command into segments.
_BLIND_BREAK = re.compile(r"[;&|()`\n\r]+")


@functools.lru_cache(maxsize=1)
def _kernel_names() -> tuple[dict[str, str], dict[str, str]]:
    """The top-level kernel scripts by file name and by module name, each key casefolded."""
    return (
        {name.casefold(): name for name in KERNEL_SCRIPTS},
        {name[: -len(".py")].casefold(): name for name in KERNEL_SCRIPTS},
    )


@functools.lru_cache(maxsize=1)
def _hook_names() -> tuple[dict[str, str], dict[str, str]]:
    """The scripts under scripts/hooks/ by file name and by module name, each key casefolded: each `.py` file in this
    file's folder (itself included), as written and with symlinks resolved."""
    here = os.path.abspath(__file__)
    names: set[str] = set()
    for folder in {os.path.dirname(here), os.path.dirname(os.path.realpath(here))}:
        names.update(name for name in os.listdir(folder) if name.endswith(".py"))
    return (
        {name.casefold(): name for name in names},
        {name[: -len(".py")].casefold(): name for name in names},
    )


def _glob_matches(name: str, pattern: str) -> bool:
    """Whether the glob `pattern` matches `name`; one longer than _NAME_MAX matches any name."""
    return len(pattern) > _NAME_MAX or fnmatch.fnmatchcase(name, pattern)


def _folder_may_be(folders: str, folder: str) -> bool:
    """Whether the folder part of a glob, casefolded, can be the folder named `folder` (`scripts`, `hooks`): it ends
    in `.`, `..`, an expansion, or a name that is `folder` or a glob matching it."""
    last = folders.rstrip("/").rpartition("/")[2]
    return last in (".", "..") or any(char in last for char in "$~`") or _glob_matches(folder, last)


def _named(word: str, names: dict[str, str], folder: str) -> list[str]:
    """The scripts of `names` (by casefolded file name) the word names, read toward the deny: a path piece of it
    that is a script's name, or a glob, matched as bash forms it from the word (the whole word, or its part after the
    last `/`), that matches one."""
    found: list[str] = []
    for variant in _brace_variants(word):
        bare = variant.replace("\\", "")
        for piece in _PATH_BREAK.split(bare):
            step = piece.casefold().rpartition("/")[2]
            if step in names:
                found.append(names[step])
        folders, slash, step = bare.casefold().rpartition("/")
        if _GLOB_CHARS.search(step) and not re.search(r"\s", step) and (not slash or _folder_may_be(folders, folder)):
            found += [name for key, name in names.items() if _glob_matches(key, step)]
    return found


def _runner(words: list[str]) -> bool:
    """Whether a segment's command word, the first of `words`, runs what its arguments name."""
    head = words[0]
    if any(char in head for char in _OPAQUE_HEAD) or "]" in head.partition("[")[2] or _BRACE_LIST.search(head):
        return True
    name = re.sub(r"""['"\\]""", "", head).casefold()
    if name in _RUNNER_HEADS or _INTERPRETER_HEAD.fullmatch(name) or name.endswith(_SCRIPT_HEAD):
        return True
    return name == "find" and any(word in _FIND_RUNS for word in words)


def _package_runner(words: list[str]) -> bool:
    """Whether a segment's command word, the first of `words`, is a package manager that runs only what its own simple
    command names (_PACKAGE_HEADS). One whose segment an unquoted `$(...)` cut short (a word that ends in `$`) is none:
    the words the substitution gives it stand in another segment."""
    if not words or any(word.endswith("$") for word in words):
        return False
    name = re.sub(r"""['"\\]""", "", words[0]).casefold()
    return name in _PACKAGE_HEADS or (name == "bun" and next((word for word in words[1:] if word[:1] != "-"), "") == "run")


# A glob character or a brace bash does not expand, as the kernel-form reading writes it: text, matching only itself,
# which no brace expansion reads (_brace_variants) and which ends a path piece (_PATH_BREAK) as a brace does.
_TEXT_GLOB = {"*": "\ue030", "?": "\ue031", "[": "\ue032", "{": "\ue033", "}": "\ue034"}


def _glob_chars_as_text(text: str) -> str:
    """`text` with each `*`, `?`, `[` and brace bash does not expand put as a character no glob holds (_TEXT_GLOB): one in
    single, double or ANSI-C quotes, one right after a backslash outside them, and one in a heredoc's body where the
    command hands no text to a shell (_hands_text_to_a_shell), whose body is then data or another program's code."""
    bodies = not _hands_text_to_a_shell(text)
    out: list[str] = []
    pending: list[tuple[str, bool]] = []  # each heredoc's delimiter and `<<-`, whose body starts at the next line break
    quote = ""
    index, size = 0, len(text)
    while index < size:
        char = text[index]
        if quote:
            if char == "\\" and quote != "'":
                following = text[index + 1 : index + 2]
                out.append("\\" + _TEXT_GLOB.get(following, following))
                index += 2
                continue
            if char == quote[-1]:
                quote = ""
            out.append(_TEXT_GLOB.get(char, char))
            index += 1
            continue
        if char == "\\":
            following = text[index + 1 : index + 2]
            out.append("\\" + _TEXT_GLOB.get(following, following))
            index += 2
            continue
        if char in "'\"":
            quote = "$'" if char == "'" and text[index - 1 : index] == "$" else char
            out.append(char)
            index += 1
            continue
        if text.startswith("<<", index) and not text.startswith("<<<", index):
            match = _HEREDOC_START.match(text, index)
            if match:
                pending.append((match.group(2), text.startswith("<<-", index)))
                out.append(text[index : match.end()])
                index = match.end()
                continue
        out.append(char)
        index += 1
        if char == "\n" and pending:
            for delimiter, dash in pending:
                while index < size:
                    end = text.find("\n", index)
                    end = size if end == -1 else end + 1
                    line = text[index:end]
                    out.append("".join(_TEXT_GLOB.get(c, c) for c in line) if bodies else line)
                    index = end
                    if (line.rstrip("\n").lstrip("\t") if dash else line.rstrip("\n")) == delimiter:
                        break
            pending.clear()
    return "".join(out)


def _blind_pieces(text: str) -> list[tuple[bool, list[str]]]:
    """`text` cut quote-blind at each `;`, `&`, `|`, paren, backquote and line break, each piece as words, with whether
    it starts inside quotes, where its first word is no command word."""
    pieces: list[tuple[bool, list[str]]] = []
    quote = ""
    start = 0
    inside = False
    for index, char in enumerate(text):
        if char in ";&|()`\n\r":
            pieces.append((inside, text[start:index]))
            start, inside = index + 1, bool(quote)
            continue
        if char in "'\"" and (not quote or quote == char) and (index == 0 or text[index - 1] != "\\" or quote == "'"):
            quote = "" if quote else char
    pieces.append((inside, text[start:]))
    out: list[tuple[bool, list[str]]] = []
    for inside, piece in pieces:
        try:
            out.append((inside, _tokenize(piece)))
        except ValueError:
            out.append((inside, piece.split()))
    return out


# --- The shell structure of a command ----------------------------------------------------------------------------------
# Where bash 5.2 puts a command's comments, heredoc bodies and substitutions, read as bash reads them, for the readings
# that must not take a comment, a case pattern or a heredoc body for code: a `#` that starts a word runs to the end of
# its line, a heredoc body runs from the line after its operator's to its delimiter line, a case pattern ends at its
# `)`, each before a quote or a `)` in it counts, so a `)` in a comment or a pattern, or an apostrophe in a body, ends
# nothing; and a `<<` in arithmetic (`$((1<<2))`, `((x <<= 1))`) is a shift. Where the reading meets text it does not
# model (an unclosed quote, a heredoc no delimiter line ends, a `(` where no command starts, a `$((` bash reads as a
# command substitution), it gives up (None), and each rule reads the command as it did without it.
class _ScanUnsure(Exception):
    """Text _shell_structure does not model."""


class _Body(NamedTuple):
    """A heredoc of a command, as _shell_structure reads it."""

    operator: int  # where its `<<` stands
    start: int  # where its body starts
    stop: int  # where its delimiter line starts
    end: int  # past its delimiter line
    quoted: bool  # its delimiter is quoted, so bash expands nothing in its body
    head: int  # where its simple command starts
    runs: bool  # bash may run the body: its command hands text to a shell, or a pipe or `>(...)` carries it on


class _Structure(NamedTuple):
    """Where a command's comments, heredocs and substitutions stand (_shell_structure)."""

    comments: tuple[tuple[int, int], ...]
    heredocs: tuple[_Body, ...]
    substitutions: tuple[tuple[int, int], ...]  # the body of each `$(...)`, `<(...)` and `>(...)`, nested ones too
    backquotes: tuple[str, ...]  # the body of each backquote substitution, as bash reads it again


_SCAN_META = frozenset(" \t\n|&;()<>")
_SCAN_OPERATORS = (
    ";;&", "<<-", "<<<", "&>>", ";;", ";&", "&&", "||", "|&", "<<", ">>", "<&", ">&", "<>", ">|", "&>", ";", "&", "|",
    "<", ">",
)  # fmt: skip
_SCAN_REDIRECTIONS = frozenset({"<", ">", ">>", "<&", ">&", "<>", ">|", "&>", "&>>", "<<<"})
# The reserved words after which the next word still starts a command, and those that open or close a compound one.
_SCAN_STARTS = frozenset({"{", "if", "then", "else", "elif", "do", "while", "until", "!", "time"})
_SCAN_OPENS = frozenset({"{", "if", "while", "until", "for", "select"})
_SCAN_CLOSES = frozenset({"}", "fi", "done"})
_SCAN_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(?:\[[^\]]*\])?\+?=")
_SCAN_FUNCTION = re.compile(r"\([ \t]*\)")


class _ShellScan:
    """One reading of _shell_structure over a text."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.comments: list[tuple[int, int]] = []
        self.heredocs: list[list] = []  # [operator, start, stop, end, quoted, head, runs, dash, delimiter, level]
        self.pending: list[list] = []
        self.substitutions: list[tuple[int, int]] = []
        self.backquotes: list[str] = []
        self.outputs = False  # a `>(...)` stands in the text
        self.level = 0

    def run(self) -> _Structure:
        self.commands(0, "")
        if self.pending:
            raise _ScanUnsure("a heredoc whose body the text ends before")
        heredocs = tuple(
            _Body(item[0], item[1], item[2], item[3], item[4], item[5], item[6] or self.outputs) for item in self.heredocs
        )
        return _Structure(tuple(self.comments), heredocs, tuple(self.substitutions), tuple(self.backquotes))

    def commands(self, index: int, closer: str) -> int:
        """Read commands from `index` to the `)` that closes them (`closer` ")") or to the end of the text; return
        where the reading stops."""
        text, size = self.text, len(self.text)
        self.level += 1
        start = True  # the next word stands where a command starts
        head = pipeline = index  # where the current simple command and pipeline start
        piped = False  # a pipe operator ends the line, so the pipeline goes on past it
        opened: list[int] = []  # the pipeline start of each compound command open here
        cases: list[str] = []  # each open case command's state: "word", "in", "pattern" or "body"
        while index < size:
            char = text[index]
            if char in " \t":
                index += 1
                continue
            if text.startswith("\\\n", index):
                index += 2
                continue
            if char == "\n":
                index = self.bodies(index + 1)
                start, head = True, index
                if not piped:
                    pipeline = index
                continue
            if char == "#":
                end = text.find("\n", index)
                end = size if end == -1 else end
                self.comments.append((index, end))
                index = end
                continue
            if cases and cases[-1] == "pattern" and char in "(|":
                index += 1
                continue
            if char == ")":
                if cases and cases[-1] == "pattern":
                    cases[-1] = "body"
                    index += 1
                    start, head = True, index
                    continue
                if cases or opened or closer != ")":
                    raise _ScanUnsure("a `)` that closes nothing")
                self.level -= 1
                return index + 1
            if char == "(":
                if text.startswith("((", index) and start:
                    index = self.arithmetic(index + 2, "))")
                elif start:
                    index = self.commands(index + 1, ")")
                else:
                    match = _SCAN_FUNCTION.match(text, index)
                    if match is None:
                        raise _ScanUnsure("a `(` where no command starts")
                    index = match.end()
                    start = True
                    continue
                start, piped = False, False
                continue
            if char in "|&;<>" and not text.startswith(("<(", ">("), index):
                operator = next(op for op in _SCAN_OPERATORS if text.startswith(op, index))
                at = index
                index += len(operator)
                if operator in ("<<", "<<-"):
                    index = self.heredoc(at, index, operator == "<<-", head)
                    continue
                if operator in _SCAN_REDIRECTIONS:
                    while index < size and text[index] in " \t":
                        index += 1
                    if index >= size or (text[index] in _SCAN_META and not text.startswith(("<(", ">("), index)):
                        raise _ScanUnsure("a redirection with no target")
                    index = self.word(index)
                    continue
                if operator in ("|", "|&"):
                    for item in self.heredocs:
                        if item[0] >= pipeline:
                            item[6] = True
                    start, head, piped = True, index, True
                    continue
                if operator in (";;", ";&", ";;&"):
                    if not cases or cases[-1] != "body":
                        raise _ScanUnsure(f"a `{operator}` outside a case command")
                    cases[-1] = "pattern"
                start, head, pipeline, piped = True, index, index, False
                continue
            end = self.word(index)
            word = text[index:end]
            index = end
            piped = False
            if cases and cases[-1] in ("word", "in"):
                if cases[-1] == "in" and word != "in":
                    raise _ScanUnsure("a case command with no `in`")
                cases[-1] = "in" if cases[-1] == "word" else "pattern"
                continue
            if cases and cases[-1] == "pattern":
                if word == "esac":
                    cases.pop()
                    pipeline = opened.pop()
                    start = False
                continue
            if not start:
                continue
            if word == "case":
                cases.append("word")
                opened.append(pipeline)
                start = False
            elif word == "esac" and cases and cases[-1] == "body":
                cases.pop()
                pipeline = opened.pop()
                start = False
            elif word in _SCAN_CLOSES:
                if not opened or (cases and len(opened) <= len(cases)):
                    raise _ScanUnsure(f"a `{word}` that closes nothing")
                pipeline = opened.pop()
                start = False
            elif word in _SCAN_OPENS or word in _SCAN_STARTS:
                if word in _SCAN_OPENS:
                    opened.append(pipeline)
                start = word in _SCAN_STARTS
            elif word == "function":
                while index < size and text[index] in " \t":
                    index += 1
                index = self.word(index)
            elif not _SCAN_ASSIGNMENT.match(word):
                start = False
        if closer:
            raise _ScanUnsure("a substitution no `)` closes")
        if cases or opened:
            raise _ScanUnsure("a compound command the text ends before closing")
        self.level -= 1
        return index

    def heredoc(self, operator: int, index: int, dash: bool, head: int) -> int:
        """Read a heredoc's delimiter word from `index`; return where it ends."""
        text, size = self.text, len(self.text)
        while index < size and text[index] in " \t":
            index += 1
        if index >= size or text[index] in _SCAN_META:
            raise _ScanUnsure("a heredoc operator with no delimiter")
        end = self.word(index)
        raw = text[index:end]
        if "$" in raw or "`" in raw:
            raise _ScanUnsure("a heredoc delimiter that holds a `$` or a backquote")
        delimiter = re.sub(r"""\\(.)|['"]""", lambda match: match.group(1) or "", raw, flags=re.DOTALL)
        item = [operator, -1, -1, -1, any(char in raw for char in "'\"\\"), head, False, dash, delimiter, self.level]
        self.heredocs.append(item)
        self.pending.append(item)
        return end

    def bodies(self, index: int) -> int:
        """Pass over the bodies of the pending heredocs from `index`, past the line break that ends their operators'
        line; return where what follows the last delimiter line starts."""
        text, size = self.text, len(self.text)
        for item in self.pending:
            if item[9] != self.level:
                raise _ScanUnsure("a heredoc whose body starts inside a substitution it does not stand in")
            item[1] = index
            while True:
                if index >= size:
                    raise _ScanUnsure("a heredoc that no delimiter line ends")
                end = text.find("\n", index)
                stop = size if end == -1 else end
                line = text[index:stop]
                after = size if end == -1 else end + 1
                if (line.lstrip("\t") if item[7] else line) == item[8]:
                    item[2], item[3] = index, after
                    break
                index = after
            if not item[4]:
                self.expansions(item[1], item[2])
            index = item[3]
        self.pending.clear()
        return index

    def expansions(self, index: int, stop: int) -> None:
        """Read the substitutions bash runs in an unquoted heredoc body, `index` to `stop`."""
        text = self.text
        while index < stop:
            char = text[index]
            if char == "\\":
                index += 2
            elif char == "$":
                moved = self.dollar(index, True)
                index = index + 1 if moved is None else moved
            elif char == "`":
                index = self.backquote(index + 1, False)
            else:
                index += 1
        if index > stop:
            raise _ScanUnsure("a substitution that runs past its heredoc's delimiter line")

    def word(self, index: int) -> int:
        """Read one word from `index`, its quotes and substitutions with it; return where it ends."""
        text, size = self.text, len(self.text)
        begin = index
        while index < size:
            char = text[index]
            if char in "<>" and text.startswith("(", index + 1) and index == begin:
                end = self.commands(index + 2, ")")
                self.substitutions.append((index + 2, end - 1))
                self.outputs = self.outputs or char == ">"
                index = end
                continue
            if char in _SCAN_META:
                if char == "(" and index > begin and text[index - 1] in "?*+@!":
                    index = self.group(index + 1)
                    continue
                break
            if char == "\\":
                index += 2
            elif char == "'":
                close = text.find("'", index + 1)
                if close == -1:
                    raise _ScanUnsure("an unclosed single quote")
                index = close + 1
            elif char == '"':
                index = self.double(index + 1)
            elif char == "$":
                moved = self.dollar(index, False)
                index = index + 1 if moved is None else moved
            elif char == "`":
                index = self.backquote(index + 1, False)
            else:
                index += 1
        if index == begin:
            raise _ScanUnsure("an empty word")
        return min(index, size)

    def dollar(self, index: int, quoted: bool) -> int | None:
        """Read what a `$` at `index` opens; return where it ends, or None where it opens nothing to read."""
        text, size = self.text, len(self.text)
        following = text[index + 1 : index + 2]
        if following == "'" and not quoted:
            end = index + 2
            while end < size and text[end] != "'":
                end += 2 if text[end] == "\\" else 1
            if end >= size:
                raise _ScanUnsure("an unclosed `$'` quote")
            return end + 1
        if following == '"' and not quoted:
            return self.double(index + 2)
        if text.startswith("$((", index):
            return self.arithmetic(index + 3, "))")
        if following == "(":
            end = self.commands(index + 2, ")")
            self.substitutions.append((index + 2, end - 1))
            return end
        if following == "{":
            return self.parameter(index + 2)
        if following == "[":
            return self.arithmetic(index + 2, "]")
        return None

    def double(self, index: int) -> int:
        """Read a double-quoted span from `index`, past its `"`; return where it ends."""
        text, size = self.text, len(self.text)
        while index < size:
            char = text[index]
            if char == "\\":
                index += 2
            elif char == '"':
                return index + 1
            elif char == "$":
                moved = self.dollar(index, True)
                index = index + 1 if moved is None else moved
            elif char == "`":
                index = self.backquote(index + 1, True)
            else:
                index += 1
        raise _ScanUnsure("an unclosed double quote")

    def backquote(self, index: int, quoted: bool) -> int:
        """Read a backquote substitution's body from `index`, as bash reads it again; return where it ends."""
        text, size = self.text, len(self.text)
        body: list[str] = []
        while index < size:
            char = text[index]
            if char == "\\" and index + 1 < size:
                following = text[index + 1]
                body.append(following if following in "$`\\" or (quoted and following == '"') else char + following)
                index += 2
                continue
            if char == "`":
                self.backquotes.append("".join(body))
                return index + 1
            body.append(char)
            index += 1
        raise _ScanUnsure("an unclosed backquote")

    def nested(self, index: int, opener: str, closer: str, last: str) -> int:
        """Read from `index` to the `closer` that closes the span, `opener` and `closer` counted, quotes and
        substitutions in it read; return past `last`, which must follow it."""
        text, size = self.text, len(self.text)
        depth = 0
        while index < size:
            char = text[index]
            if char == "\\":
                index += 2
                continue
            if char == "'":
                close = text.find("'", index + 1)
                if close == -1:
                    raise _ScanUnsure("an unclosed single quote")
                index = close + 1
                continue
            if char == '"':
                index = self.double(index + 1)
                continue
            if char == "$":
                moved = self.dollar(index, True)
                if moved is not None:
                    index = moved
                    continue
            elif char == "`":
                index = self.backquote(index + 1, False)
                continue
            elif char == opener:
                depth += 1
            elif char == closer:
                if depth == 0:
                    if not text.startswith(last, index):
                        raise _ScanUnsure("a `$((` bash reads as a command substitution")
                    return index + len(last)
                depth -= 1
            index += 1
        raise _ScanUnsure(f"a span no `{last}` closes")

    def arithmetic(self, index: int, closer: str) -> int:
        return self.nested(index, "[" if closer == "]" else "(", closer[0], closer)

    def parameter(self, index: int) -> int:
        return self.nested(index, "{", "}", "}")

    def group(self, index: int) -> int:
        return self.nested(index, "(", ")", ")")


@functools.lru_cache(maxsize=256)
def _shell_structure(text: str) -> _Structure | None:
    """Where bash puts `text`'s comments, heredocs and substitutions (the section comment above), each heredoc with
    whether bash may run its body: its simple command hands text to a shell (_segment_hands_off), or a pipe or a
    `>(...)` carries it on; None where the reading is unsure."""
    try:
        structure = _ShellScan(text).run()
    except (_ScanUnsure, RecursionError):
        return None
    heredocs = []
    for body in structure.heredocs:
        line = text.find("\n", body.operator)
        segments = _quoted_segments(text[body.head : body.operator] + text[body.operator : line if line != -1 else len(text)])
        runs = body.runs or not segments or _segment_hands_off(segments[0])
        heredocs.append(body._replace(runs=runs))
    return structure._replace(heredocs=tuple(heredocs))


def _skeleton(text: str, structure: _Structure) -> str:
    """`text` without its comments and its heredoc bodies, each delimiter line with them: what bash reads as the
    command's own words (_shell_structure)."""
    cuts = sorted([(start, end, "") for start, end in structure.comments] + [(body.start, body.end, "") for body in structure.heredocs])
    return _cut(text, cuts)


def _substitution_texts(text: str) -> list[str]:
    """The text bash runs as commands inside `text` beside its own words: the body of each command or process
    substitution and each backquote body, nested ones too, as _shell_structure reads them, and each heredoc body
    bash may run (its own simple command hands text to a shell, or a pipe or a `>(...)` carries it on), not one fed
    to a command that reads it as data or as another language's code, whatever else the command holds. A heredoc
    body under a quoted delimiter is text, its `$(...)` none. Where
    _shell_structure is unsure, the rough reading (_rough_substitution_texts)."""
    structure = _shell_structure(text)
    if structure is None:
        return _rough_substitution_texts(text)
    bodies = [text[start:stop] for start, stop in structure.substitutions] + list(structure.backquotes)
    bodies += [text[body.start : body.stop] for body in structure.heredocs if body.runs]
    return bodies


def _rough_substitution_texts(text: str) -> list[str]:
    """Each command or process substitution's body in `text` and each backquote body, outside single quotes, nested
    ones too, its end found with the quotes inside it read: a `(` in a quoted pattern inside `$(...)` ends nothing. A
    body no closer ends runs to the end of the text. It reads no comment, case pattern or heredoc body as bash does,
    so it serves only where _shell_structure is unsure."""
    out: list[str] = []

    def scan(index: int, closer: str) -> int:
        quote = ""
        depth = 0
        while index < len(text):
            char = text[index]
            if quote == "'":
                quote = "" if char == "'" else quote
                index += 1
                continue
            if char == "\\":
                index += 2
                continue
            if closer == "`" and char == "`":
                return index + 1
            if quote == '"':
                if char == '"':
                    quote = ""
            elif char in "'\"":
                quote = char
            elif char == "(" and not text.startswith(("$(", "<(", ">("), index - 1 if index else index):
                depth += 1
            elif char == ")" and closer == ")":
                if depth == 0:
                    return index + 1
                depth -= 1
            if (text.startswith("$(", index) or (not quote and text.startswith(("<(", ">("), index))):
                start = index + 2
                end = scan(start, ")")
                out.append(text[start : end - 1] if end <= len(text) and text[end - 1 : end] == ")" else text[start:end])
                index = end
                continue
            if char == "`" and closer != "`":
                start = index + 1
                end = scan(start, "`")
                out.append(text[start : end - 1] if text[end - 1 : end] == "`" else text[start:end])
                index = end
                continue
            index += 1
        return index

    scan(0, "")
    return out


def _evaluates_later(text: str) -> bool:
    """Whether `text` holds what makes bash evaluate a word of it later (_EVALUATED_LATER): the marks of a prompt or of
    arithmetic anywhere, a word of _EVALUATING_WORDS where a command's word stands, after `command` or `builtin` too, or
    a `-v` or `-R` among the operands of `test`, `[` or `[[`, whose `&&`, `||` and parens start no command, or a `-v`
    among those of `printf`. Anywhere in a text whose quoting does not parse."""
    if _EVALUATED_LATER.search(text):
        return True
    if not _EVALUATED_ANYWHERE.search(text):
        return False
    structure = _shell_structure(text)
    segments = _quoted_segments(_skeleton(text, structure) if structure is not None else text)
    if not segments:
        return True
    open_test = False
    for words in segments:
        rest = _strip_leading_noise(words)
        while rest[:1] in (["command"], ["builtin"]):
            rest = rest[1:]
        if not open_test and rest[:1] and rest[0] in _EVALUATING_WORDS:
            return True
        open_test = open_test or rest[:1] == ["[["]
        if (open_test or rest[:1] in (["test"], ["["])) and ("-v" in words or "-R" in words):
            return True
        if rest[:1] == ["printf"] and "-v" in words:
            return True
        open_test = open_test and "]]" not in words
    return False


def _later_substitutions(text: str) -> list[str]:
    """The bodies of each `$(...)` and backquote substitution a word of `text` holds once bash has read it, its quotes
    taken out (_written_words), where the text holds what makes bash evaluate such a word later (_evaluates_later:
    `PS4='$(...)'; set -x`, `test -v 'a[$(...)]'`, `(( x ))`); none elsewhere, since bash runs nothing in quotes."""
    if not _evaluates_later(text):
        return []
    bodies: list[str] = []
    for _written, read in _written_words(text):
        if "$(" in read or "`" in read:
            bodies += _substitution_texts(read)
    return bodies


def _shell_payloads(text: str) -> list[str]:
    """The text a shell runs in `text` (_payload_texts)."""
    return [payload for payload, _package in _payload_texts(text)]


@functools.lru_cache(maxsize=1024)
def _payload_texts(text: str) -> tuple[tuple[str, bool], ...]:
    """The text a shell runs in `text`, as bash hands it over, each with whether the simple command of a package
    manager hands it on (_package_runner): each command or process substitution's body; the word
    after a shell's `-c` (or a cluster that holds `c`), or its here-string; `eval`'s words, joined; each later word of
    a command that hands its arguments to a shell (`watch`, `su`, `ssh` and the others); the text a command hands on
    as code (_code_words: env's `-S`, trap's action, mapfile's `-C`); and, where a shell given no such text reads its
    standard input (`... | bash`), each word of each segment a pipe feeds it (_piped_from), read as code in case it is
    one. A
    command word counts only where _command_words finds one, and one the reading cannot name (_unnamed) counts as a
    shell. The segments are those of the text without its comments and heredoc bodies where _shell_structure reads
    them; where it is unsure, those of the text as written and, beside them, of the text as _lexable reads it, and
    where the text as written does not parse, each word of it quote-blind counts too."""
    payloads = [(body, False) for body in _substitution_texts(text) + _later_substitutions(text)]
    structure = _shell_structure(text)
    segments = _quoted_segments(_skeleton(text, structure)) if structure is not None else []
    if not segments:
        segments = _quoted_segments(text)
        if not segments and text.strip():
            payloads += [(word, False) for piece in _blind_pieces(text) for word in piece[1]]
        segments += _quoted_segments(_lexable(text))
    readers: list[int] = []  # the segments that hold a shell reading its standard input
    fed = _piped_from(_skeleton(text, structure)) if structure is not None else None
    for at, words in enumerate(segments):
        handed: list[str] = []
        for index in _command_words(words):
            word = words[index]
            name = word.rpartition("/")[2]
            rest = words[index + 1 :]
            code = _code_words(words, index)
            if name == "eval":
                handed.append(" ".join(rest[1:] if rest[:1] == ["--"] else rest))
            elif _SHELL_NAME.fullmatch(name) or _unnamed(words, index):
                flag = next((at for at, word in enumerate(rest) if _PAYLOAD_FLAG.match(word)), None)
                if flag is not None:
                    handed += rest[flag + 1 : flag + 2]
                elif "<<<" in rest:
                    handed += rest[rest.index("<<<") + 1 : rest.index("<<<") + 2]
                elif all(word.startswith("-") for word in rest):
                    readers.append(at)
            elif _SHELL_RUNNERS.fullmatch(name) and name not in ("source", "."):
                handed += rest
            elif code:
                handed += code
            else:
                continue
            break
        package = bool(handed) and _package_runner(_strip_leading_noise(words))
        payloads += [(payload, package) for payload in handed]
    for at in readers:
        sources = range(len(segments)) if fed is None or len(fed) != len(segments) else fed[at]
        payloads += [(word, False) for source in sources if source not in readers for word in segments[source]]
    return tuple(payloads)


def _piped_from(text: str) -> list[list[int]] | None:
    """For each segment of `text` as _quoted_segments cuts it, the segments before it in its pipeline, whose output a
    pipe carries into it; all those before it where a compound command closes in the pipeline (`{ ...; } | bash`), so
    what the group runs counts too; None where the text does not read."""
    lexer = _Lexer(_mask_quoted(text), posix=True, punctuation_chars=_PUNCTUATION)
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    try:
        tokens = list(lexer)
    except ValueError:
        return None
    starts: list[int] = []  # each segment's pipeline start, as a segment index
    words: list[list[str]] = [[]]
    start = 0
    for token in tokens:
        operators = _operators(token)
        if operators is None:
            words[-1].append(token)
            continue
        for operator in operators:
            if operator not in _CONTROL_OPERATORS:
                words[-1].append(operator)
                continue
            if words[-1]:
                starts.append(start)
                words.append([])
            if operator not in ("|", "|&"):
                start = len(starts)
    if words[-1]:
        starts.append(start)
    fed: list[list[int]] = []
    for at, start in enumerate(starts):
        before = list(range(start, at))
        if any(words[source][:1] and words[source][0] in ("}", ")", "done", "fi", "esac") for source in before):
            before = list(range(at))
        fed.append(before)
    return fed


def _kernel_segments(
    command: str, depth: int = _PAYLOAD_DEPTH, read: set[tuple[str, int]] | None = None
) -> tuple[list[list[str]], list[list[str]], list[tuple[str, int]]]:
    """The segments of a command whose first word is a command word, and every segment, each as words, and each text a
    package manager's own simple command hands to a shell, with the levels left to read in it, whose segments are in
    neither, read as the section comment above says: the command's own segments (_text_segments), and those of the
    command with each backslash-newline pair bash takes out gone (_joined_lines), and with every such pair gone,
    whatever the quotes, where a comment or an ANSI-C quote misleads that reading; then the text a shell
    runs in it (_payload_texts), taken from the command before its glob characters are read as text, `depth` levels
    down, cut quote-aware, and quote-blind where _shell_structure is unsure of it (_unsure_pieces), a quote-blind piece
    that starts inside quotes counting for its words alone; past the depth cap, the words of text that still hands some
    to a shell, quote-blind, its quotes taken out. `read` holds each text read already, with its `depth`, whose
    segments are then in the caller's, so a text several others hold (a nested `$(...)`) is read once a level."""
    read = set() if read is None else read
    raw, own_heads, own_every, payloads = _text_segments(command)
    heads, every = list(own_heads), list(own_every)
    calls: list[tuple[str, int]] = []
    for joined in (_joined_lines(raw), raw.replace("\\\n", "")):
        if joined == raw or (joined, depth) in read:
            continue
        read.add((joined, depth))
        joined_heads, joined_every, joined_calls = _kernel_segments(joined, depth, read)
        heads += joined_heads
        every += joined_every
        calls += joined_calls
    if depth:
        for payload, package in payloads:
            if package:
                calls.append((payload, depth - 1))
                continue
            if (payload, depth - 1) in read:
                continue
            read.add((payload, depth - 1))
            inner_heads, inner_every, inner_calls = _kernel_segments(payload, depth - 1, read)
            heads += inner_heads
            every += inner_every
            calls += inner_calls
            for inside, words in _unsure_pieces(payload):
                every.append(words)
                if not inside:
                    heads.append(words)
    elif _hands_text_to_a_shell(raw, blind=True):
        # Past the depth cap the text a shell runs here is read no further: its words count quote-blind, with every
        # quote and backslash taken out, so a script it names counts however deep it is spelled.
        for _inside, words in _blind_pieces(re.sub(r"""['"\\]""", "", raw)):
            every.append(words)
            heads.append(words)
    return heads, every, list(dict.fromkeys(calls))


@functools.lru_cache(maxsize=1024)
def _text_segments(command: str) -> tuple[str, tuple[list[str], ...], tuple[list[str], ...], tuple[tuple[str, bool], ...]]:
    """One text as the kernel-form reading reads it, kept, so a text that stands in several others is lexed once: the
    text without each heredoc body that is only data, its delimiter line kept (_body_cuts), so the rest still reads as
    heredocs; its segments whose first word is a command word, and every segment, in its readings cut quote-aware, or
    quote-blind where no reading's quoting parses; and the text a shell runs in it (_payload_texts). No caller changes
    a segment."""
    raw = _cut(command, _body_cuts(command, _heredoc_data_cuts(command)))
    text = _glob_chars_as_text(raw)
    structure = _shell_structure(raw)
    readings = [text, _lexable(text), _extglob_reading(text), _decode_ansi_c(text)]
    if structure is not None:
        readings.append(_skeleton(text, structure))
    readings = list(dict.fromkeys(readings))
    heads = [segment for reading in readings for segment in _quoted_segments(reading)]
    every = list(heads)
    blind = readings if not heads else [text] if structure is None and not _quoted_segments(text) else []
    for reading in blind:
        for inside, words in _blind_pieces(reading):
            every.append(words)
            if not inside:
                heads.append(words)
    every += _xargs_input(heads)
    raws = dict.fromkeys((raw, _lexable(raw), _extglob_reading(raw), _decode_ansi_c(raw)))
    payloads = dict.fromkeys(pair for reading in raws for pair in _payload_texts(reading))
    return raw, tuple(heads), tuple(every), tuple(payloads)


@functools.lru_cache(maxsize=1024)
def _unsure_pieces(payload: str) -> tuple[tuple[bool, list[str]], ...]:
    """The quote-blind pieces of a text a shell runs (_blind_pieces), its glob characters read as text, where
    _shell_structure is unsure of it or what it leaves does not parse; none elsewhere."""
    structure = _shell_structure(payload)
    if structure is not None and _quoted_segments(_skeleton(payload, structure)):
        return ()
    return tuple(_blind_pieces(_glob_chars_as_text(payload)))


def _xargs_input(heads: list[list[str]]) -> list[list[str]]:
    """Where a segment's command is xargs, the words of every other segment with their quotes taken out, as xargs
    reads its input: `echo 'gate_"e"val.py' | xargs python3` hands python3 `gate_eval.py`."""
    if not any(_strip_leading_noise(words)[:1] == ["xargs"] for words in heads):
        return []
    return [[re.sub(r"""['"\\]""", "", word) for word in words] for words in heads]


def _extglob_reading(text: str) -> str:
    """`text` with each extglob group (`@(...)`, `*(...)`, `!(...)`, `+(...)`, `?(...)`) bash may read outside quotes
    and heredoc bodies read as a `*`: a group in quotes or in a body bash reads as text is left as it is."""
    if not _EXTGLOB.search(text):
        return text
    structure = _shell_structure(text)
    kept = [(body.start, body.end) for body in structure.heredocs] if structure is not None else []
    quote = ""
    index = 0
    while index < len(text):
        char = text[index]
        if char == "\\" and quote != "'":
            index += 2
            continue
        if quote:
            if char == quote:
                kept[-1] = (kept[-1][0], index + 1)
                quote = ""
        elif char in "'\"":
            quote = char
            kept.append((index, len(text)))
        index += 1

    def read(match: re.Match[str]) -> str:
        inside = any(start < match.end() and match.start() < end for start, end in kept)
        return match.group(0) if inside else "*"

    return _EXTGLOB.sub(read, text)


def _scripts_run(
    command: str,
    names: tuple[dict[str, str], dict[str, str]],
    folder: str,
    depth: int = _PAYLOAD_DEPTH,
    read: set[tuple[str, int]] | None = None,
) -> list[str]:
    """The scripts of `names` (by file name, by module name) the command runs, read toward the deny (see the
    section comment above), `depth` levels down, sorted; none when it runs none. `read` holds each text of a package
    manager read already, with its `depth`, whose scripts are then in the caller's."""
    files, modules = names
    read = set() if read is None else read
    if (command, depth) in read:
        return []
    read.add((command, depth))
    heads, every, calls = _kernel_segments(command, depth)
    found = [name for call, levels in calls for name in _scripts_run(call, names, folder, levels, read)]
    runs = False
    packages: list[list[str]] = []
    for words in heads:
        rest = _strip_leading_noise(words)
        if _package_runner(rest) and not _braced_head(words, rest):
            packages.append(words)
            continue
        runs = runs or (bool(rest) and (bool(_named(rest[0], files, folder)) or _runner(rest))) or _braced_head(words, rest)
    for words in every if runs else packages:
        rest = _strip_leading_noise(words)
        runner = bool(rest) and (bool(_named(rest[0], files, folder)) or _runner(rest)) or _braced_head(words, rest)
        for index, word in enumerate(words):
            found += _named(word, files, folder)
            module = _MODULE_OPTION.fullmatch(word) if runner else None
            if module:
                target = module.group(1) or "".join(words[index + 1 : index + 2])
                stem = target.rpartition(".")[2].casefold()
                if stem in modules:
                    found.append(modules[stem])
    return sorted(set(found))


def _braced_head(words: list[str], rest: list[str]) -> bool:
    """Whether a segment's command word, or a word ahead of it, holds a brace list or sequence, whose command bash
    finds only as it expands it (`{python3,} x.py`): a `{` glued to a word is no group opener to bash."""
    return any(_BRACE_LIST.search(word) for word in words[: len(words) - len(rest) + 1])


def _kernel_paths() -> frozenset[str]:
    """The paths of the top-level kernel scripts in this skill's scripts folder, as written and with symlinks
    resolved."""
    folders = {_scripts_dir(), os.path.realpath(_scripts_dir())}
    return frozenset(os.path.join(folder, name) for folder in folders for name in KERNEL_SCRIPTS)


# One word of the exact form as bash reads it with no expansion: bare characters no shell treats as special (ASCII
# letters, digits and `_@%+=:,./-`, and any character past ASCII but a lone surrogate, on none of which bash splits a
# word or expands it), a single-quoted span, a double-quoted one holding no `$`, backquote or backslash, or one
# escaped character. None of them holds a line break or a carriage return, a `#` outside quotes, or a `$` or a
# backquote outside single quotes, so a word the exact form reads is one bash reads alike, once a backslash right
# after a character past ASCII outside single quotes (_backslash_after_wide) and an ASCII digit right after one,
# inside quotes or out (_digit_after_wide), are refused.
_EXACT_WORD = re.compile(r"""(?:[A-Za-z0-9_@%+=:,./\x80-\ud7ff\ue000-\U0010ffff-]|'[^'\n\r]*'|"[^"$`\\\n\r]*"|\\[^\n\r$`#])+""")
_EXACT_BLANKS = re.compile(r"[ \t]+")
# What bash reads as blanks around a command line: a space, a tab, and a line break that ends an empty line or the
# last one. `str.strip` removes more (a vertical tab, a form feed, the separators \x1c to \x1f, U+0085, a no-break
# space, the other Unicode spaces), each of which bash reads as text of a word.
_LINE_BLANKS = " \t\n"


def _backslash_after_wide(text: str) -> bool:
    """Whether `text` holds, outside single quotes, a backslash right after a character past ASCII, an escaped one
    included. Claude Code sends the command as UTF-8, where such a character ends in a byte from 0x80 to 0xBF; in a
    GB18030, GBK, Big5 or Big5-HKSCS locale bash reads that byte as the lead byte of a two-byte character and the
    backslash (0x5C) as its trail byte, so the backslash escapes nothing and an escaped `;` or a line continuation
    ends the command there. It and an ASCII digit (_digit_after_wide) are the bytes the exact form admits after such a
    character that bash in one of those locales reads into it with an effect: blanks, quotes, `#`, `$` and the other
    ASCII bytes it admits bare (`%+,-./:=`) are no trail byte in any of them, and the other bytes they fold in as a
    trail byte (letters, `@` and `_`, and inside quotes `[]^{|}~`, and inside single quotes a backquote or a
    backslash) mean nothing to bash there, so the word's bytes stay the same."""
    quote, previous = "", ""
    index, size = 0, len(text)
    while index < size:
        char = text[index]
        if char == "\\" and quote != "'":
            if previous > "\x7f":
                return True
            previous = text[index + 1 : index + 2]
            index += 2
            continue
        if char in "'\"" and quote in ("", char):
            quote = "" if quote else char
        previous = char
        index += 1
    return False


_DIGIT_AFTER_WIDE = re.compile(r"[^\x00-\x7f][0-9]")


def _digit_after_wide(text: str) -> bool:
    """Whether `text` holds an ASCII digit right after a character past ASCII, an escaped one included, inside quotes
    or out. Claude Code sends the command as UTF-8, where such a character ends in a byte from 0x80 to 0xBF; in a
    GB18030 locale bash may read that byte as the lead byte of a four-byte character and the digit (0x30 to 0x39) as
    its second byte, and glibc answers that the character is still incomplete at the byte after the digit, whatever
    that byte is, so bash takes it into the character too: a quote that opens or closes quoted text there, a backslash
    or a blank loses its meaning, and a `;` hidden in quotes after it ends the command. The byte after the digit can
    be any, so the digit itself is refused, wherever it stands."""
    return _DIGIT_AFTER_WIDE.search(text) is not None


def _spelled(text: str) -> str:
    """`text`, shell words as written, with an empty quote pair between each character past ASCII and an ASCII digit
    right after it, in the quoting that stands there: `''` outside quotes and inside single quotes, `""` inside double
    quotes. A quote is no byte bash in any of the double-byte locales takes into a character (_backslash_after_wide),
    so bash reads the words alike in each of them and in a UTF-8 one, and the exact form, which refuses a digit right
    after such a character (_digit_after_wide), admits them: `项目2` is written `项目''2`, `'项目2'` is written
    `'项目''2'`. Every command the guard prints for a session to run, and every word its deny names, is written so."""
    out: list[str] = []
    quote = ""
    index, size = 0, len(text)
    while index < size:
        char = text[index]
        step = 2 if char == "\\" and quote != "'" else 1
        piece = text[index : index + step]
        if char in "'\"" and quote in ("", char):
            quote = "" if quote else char
        out.append(piece)
        index += step
        if index < size and piece[-1] > "\x7f" and text[index] in "0123456789":
            out.append('""' if quote == '"' else "''")
    return "".join(out)


def _quoted(word: str) -> str:
    """`word` as `shlex.quote` writes it, each ASCII digit right after a character past ASCII spelled (_spelled)."""
    return _spelled(shlex.quote(word))


def _shell_words(text: str) -> list[str]:
    """The words of `text` as written, quotes and escapes kept, split at each blank or line break outside quotes."""
    words: list[str] = []
    current: list[str] = []
    quote = ""
    index, size = 0, len(text)
    while index < size:
        char = text[index]
        if char in " \t\n" and not quote:
            if current:
                words.append("".join(current))
                current = []
            index += 1
            continue
        step = 2 if char == "\\" and quote != "'" else 1
        if char in "'\"" and quote in ("", char):
            quote = "" if quote else char
        current.append(text[index : index + step])
        index += step
    if current:
        words.append("".join(current))
    return words


def _digit_pairs_text(command: str) -> str:
    """Where `command` holds an ASCII digit right after a character past ASCII, the sentence a kernel-form deny adds:
    each word that holds one, as written, the character and the digit, and the word spelled as the guard admits it
    (_spelled); empty where it holds none."""
    named = []
    for word in dict.fromkeys(_shell_words(command)):
        pairs = list(dict.fromkeys(match.group() for match in _DIGIT_AFTER_WIDE.finditer(word)))
        if not pairs:
            continue
        where = ", and ".join(f"the digit {pair[1]} right after the character {pair[0]}" for pair in pairs)
        named.append(f"`{word}` ({where}), written `{_spelled(word)}`")
    if not named:
        return ""
    return (
        "The command holds an ASCII digit right after a character past ASCII, which bash in a GB18030 locale may read "
        "as the start of one character that takes in the byte after the digit, so the guard refuses it wherever it "
        "stands, inside quotes or out: write each such word with an empty quote pair between the character and the "
        "digit, which bash reads as the same text in every locale: " + "; ".join(named) + ". "
    )


# What a shell expands in a word outside every quote, beside a `$` and a backquote, which it reads inside double quotes
# too: a tilde, a glob and a brace.
_EXPANDS_BARE = frozenset("~*?[{")


def _expansion_at(word: str) -> int | None:
    """Where `word`, as a command writes it, first holds what the exact form refuses as an expansion: a `$` or a
    backquote outside single quotes, an escaped one included, or a bare `~`, `*`, `?`, `[` or `{`; None for none."""
    quote = ""
    index, size = 0, len(word)
    while index < size:
        char = word[index]
        escapes = char == "\\" and quote != "'"
        read = word[index + 1 : index + 2] if escapes else char
        if quote != "'" and read in ("$", "`"):
            return index
        if not quote and char in _EXPANDS_BARE:
            return index
        if char in "'\"" and quote in ("", char):
            quote = "" if quote else char
        index += 2 if escapes else 1
    return None


def _written_commands(command: str, depth: int = _PAYLOAD_DEPTH) -> list[list[str]]:
    """The words of each simple command of `command` as written, quotes and escapes kept, and of those a substitution
    in it runs, `depth` levels down. A redirection with its target, a heredoc's body and a comment are no words. From
    text the scan is unsure of on, the words are those plain quoting gives, all of the command they stand in."""
    text = _joined_lines(command)
    commands: list[list[str]] = [[]]
    scan = _ShellScan(text)
    target = False  # the next word is a redirection's target
    index, size = 0, len(text)
    try:
        while index < size:
            char = text[index]
            if char in " \t":
                index += 1
            elif char == "\n":
                commands.append([])
                index = scan.bodies(index + 1)
            elif char == "#":
                end = text.find("\n", index)
                index = size if end == -1 else end
            elif char in _SCAN_META and not text.startswith(("<(", ">("), index):
                operator = next((op for op in _SCAN_OPERATORS if text.startswith(op, index)), char)
                index += len(operator)
                if operator in ("<<", "<<-"):
                    index = scan.heredoc(index, index, operator == "<<-", index)
                elif operator in _SCAN_REDIRECTIONS:
                    target = True
                else:
                    commands.append([])
            else:
                end = scan.word(index)
                if not target:
                    commands[-1].append(text[index:end])
                target = False
                index = end
    except (_ScanUnsure, RecursionError):
        commands[-1] += _shell_words(text[index:])
    if depth:
        past = 0
        for start, stop in sorted(scan.substitutions):
            # The substitutions inside this one are read with its own text.
            if start >= past:
                commands += _written_commands(text[start:stop], depth - 1)
                past = stop
        for body in scan.backquotes:
            commands += _written_commands(body, depth - 1)
    return commands


def _script_at(words: list[str]) -> int | None:
    """Where in `words`, each as a command writes it, the first that names a top-level kernel script stands: as written,
    else with its quotes off, where they split the name (`pre'flight'_check.py`); None where none does."""
    names = _kernel_names()[0]
    for read in (words, [re.sub(r"""['"]""", "", word) for word in words]):
        for index, word in enumerate(read):
            if _named(word, names, "scripts"):
                return index
    return None


def _expansion_text(command: str) -> str:
    """Where a call of a top-level kernel script in `command` holds an expansion in a word from the script's path on,
    the sentences a kernel-form deny adds: each such word, as written, one longer than _SEGMENT_SHOWN cut to the text
    around its first expansion, and the way out; empty where none does."""
    held: list[str] = []
    for words in _written_commands(command):
        at = _script_at(words)
        head = _strip_leading_noise(words)
        # A command that only carries text naming the script, such as a message, is no call of it.
        if at is None or not head or not _runner(head):
            continue
        for word in words[at:]:
            found = _expansion_at(word)
            if found is None:
                continue
            start = max(0, found - _SEGMENT_SHOWN // 2) if len(word) > _SEGMENT_SHOWN else 0
            stop = start + _SEGMENT_SHOWN
            held.append(("..." if start else "") + word[start:stop] + ("..." if stop < len(word) else ""))
    if not held:
        return ""
    shown = list(dict.fromkeys(held))
    return (
        f"The command holds an expansion in the word{'s' if len(shown) > 1 else ''} "
        + ", ".join(f"`{word}`" for word in shown)
        + ". The shell may put other text in place of one before the script starts, so the guard lets through no kernel "
        "call that holds a `$` or a backquote outside single quotes, or a `~`, `*`, `?`, `[` or `{` outside quotes. The "
        "way out of an expansion: write the command's words out in full, each as the text the script is to get, in "
        "single quotes where that text holds such a character. "
    )


@functools.lru_cache(maxsize=1024)
def _joined_lines(text: str) -> str:
    """`text` with each backslash-newline pair taken out where bash takes it out before it splits words: outside
    quotes and inside double quotes, never inside single quotes. Quotes are read as plain quoting; from a `$`, a
    backquote or a `#` on, where bash may read them otherwise (an ANSI-C quote, a comment), the exact form refuses the
    command whatever this gives. That reason holds for the exact form alone: the search for script names also reads the
    text with every such pair taken out, whatever the quotes (_kernel_segments)."""
    out: list[str] = []
    quote = ""
    index, size = 0, len(text)
    while index < size:
        char = text[index]
        if char == "\\" and quote != "'":
            pair = text[index : index + 2]
            if pair != "\\\n":
                out.append(pair)
            index += 2
            continue
        if char in "'\"" and quote in ("", char):
            quote = "" if quote else char
        out.append(char)
        index += 1
    return "".join(out)


def _exact_words(command: str) -> list[str] | None:
    """The words bash runs `command` with when it reads it as one simple command with no expansion; None where it
    may read it otherwise. The command is read as bash reads it, in a UTF-8 locale and in a GB18030, GBK, Big5 or
    Big5-HKSCS one alike, or refused: a backslash right after a character past ASCII outside single quotes, which
    bash in those double-byte locales reads as part of that character (_backslash_after_wide), and an ASCII digit
    right after one, inside quotes or out, which bash in a GB18030 locale reads as the start of a four-byte character
    that also takes in the byte after the digit (_digit_after_wide), refuse it; each backslash-newline pair bash takes
    out before it splits words is taken out (_joined_lines), and the blanks bash reads around the line are trimmed,
    those alone; then a line break or a carriage return left anywhere, a `#` that starts a word outside quotes, a `$`
    or a backquote outside single quotes, and any other character no word of _EXACT_WORD holds outside quotes (an
    operator, a redirection, a glob, a brace, a tilde) refuse it. What is left is words of _EXACT_WORD between spaces
    and tabs, each read as bash reads it: a single-quoted span, and a double-quoted one with no `$`, backquote or
    backslash, are text."""
    if _backslash_after_wide(command) or _digit_after_wide(command):
        return None
    text = _joined_lines(command).strip(_LINE_BLANKS)
    words: list[str] = []
    index = 0
    while True:
        match = _EXACT_WORD.match(text, index)
        if match is None:
            return None
        words += _tokenize(match.group())
        if match.end() == len(text):
            return words
        blanks = _EXACT_BLANKS.match(text, match.end())
        if blanks is None:
            return None
        index = blanks.end()


def _exact_kernel_call(command: str, start: str) -> bool:
    """Whether bash runs the whole command as one simple command in the kernel start form, as _exact_words reads it:
    the recorded start path, `-I -S -B` and the path of a top-level kernel script in this skill's scripts folder,
    then its arguments, each a word bash expands nothing of."""
    words = _exact_words(command)
    return (
        words is not None
        and len(words) >= 5
        and words[0] == start
        and tuple(words[1:4]) == _KERNEL_START_FLAGS
        and words[4] in _kernel_paths()
    )


def _accepted_command(start: str, name: str) -> str:
    """The kernel start form of the script `name`, each path as `shlex.quote` writes it, each ASCII digit right after
    a character past ASCII spelled (_quoted), so the exact form admits it."""
    return " ".join([_quoted(start), *_KERNEL_START_FLAGS, _quoted(os.path.join(_scripts_dir(), name))])


# How the operator ends the state of two guards, "that file" being a linked worktree's own local settings file: the words of
# the RED a story start gives there (TWO_GUARDS_WAY_OUT, lib/settings_layers.py).
TWO_GUARDS_WAY_OUT = "take UCG's hook entries out of that file by hand, in a terminal, and start a new session there"
# The section of docs/troubleshooting.md on it, by its title and by its address on the documentation site.
_TWO_GUARDS_SECTION = "Two guards in a linked worktree"
_TWO_GUARDS_ADDRESS = "https://armelhbobdad.github.io/bmad-module-ultracode-goal/troubleshooting/#two-guards-in-a-linked-worktree"


def _two_guards_text(command: str) -> str:
    """What the deny of `command` says beside its own way out where that command is one simple command that starts a kernel
    script on the kernel start form's flags from a scripts folder that is not this guard's, as a call does whose words come
    from another guard's hook command; empty for any other. Claude Code runs the guards of both local settings files of a
    linked worktree, so where the two name different skill copies each of them refuses the calls the other lets through,
    the story start that would tell of it among them."""
    words = _exact_words(command)
    if words is None or len(words) < 5 or tuple(words[1:4]) != _KERNEL_START_FLAGS:
        return ""
    script = os.path.normpath(words[4])
    folder, name = os.path.split(script)
    if name not in KERNEL_SCRIPTS or os.path.basename(folder) != "scripts" or script in _kernel_paths():
        return ""
    return (
        "The script it names is one of another skill copy. Where two guards refuse each other's scripts, in a linked worktree "
        "whose own .claude/settings.local.json holds UCG hook commands other than those of the main checkout's file, the way "
        f"out is the operator's: {TWO_GUARDS_WAY_OUT}. "
    )


def _hook_script_gate(command: str) -> None:
    """Refuse a Bash command that runs a script under scripts/hooks/, on a repository where the kernel start form
    is in force, whatever its segment folders hold."""
    if _pinned_common_dir() is None:
        return
    names = _scripts_run(command, _hook_names(), "hooks")
    if names:
        _deny(
            f"UltraCode-Goal guard, rule {_HOOK_SCRIPT_RULE}: refusing this Bash command, because it runs "
            f"{', '.join(names)}, a script under scripts/hooks/, which no tool call runs on this repository, which a "
            "segment launch pinned. The way out: Claude Code starts the hooks itself, from the hook commands in the "
            "local settings file, and a test run exercises one (the hook's tests start it on a sample input). "
            # A glob of a kernel call may match a hook script's name, and this deny then comes first.
            + _expansion_text(command)
            + _message_way("a hook script")
        )


# The kernel script that launches a segment, and so writes a segment record.
_PREFLIGHT = "preflight_check.py"
# The two kernel scripts the kernel-form rule lets through on a pinned repository where no segment folder holds a readable
# record with a start path: that one, and the one that records the operator's entry a launch waits for, a broken-state
# ruling over a broken pin pair, any entry a launch consumes over a sound one with a pinned file changed.
_NO_START_SCRIPTS = (_PREFLIGHT, "resolve_write.py")


def _pin_reads_broken(common_dir: str) -> bool:
    """Whether the pin library reads the pin pair of the repository whose git common dir is `common_dir` as broken
    (the fenced pin_pair_sound), by the pin-history hashes the current segment's record carries."""
    carried = set()
    for entry in _record_entries(common_dir):
        hashes = entry.get(CARRIED_KEY)
        if isinstance(hashes, list):
            carried.update(value for value in hashes if isinstance(value, str))
    return not pin_pair_sound(common_dir, carried)


def _no_start_gate(command: str) -> None:
    """On a pinned repository where no segment folder holds a readable record with a start path, refuse a Bash
    command that runs a top-level kernel script, failing closed rather than keeping 8.0.0's rules: all but the scripts of
    _NO_START_SCRIPTS in the kernel start form on the start path the guard's own hook command names. The deny names
    preflight, whose segment launch writes a record, as the way out where the pin library reads the pin pair as sound,
    and the way out it gives for a broken pin first where it does not, since a launch writes a pin over a broken pair
    only where the step log holds a broken-state ruling no launch has consumed: the step of `/ucg-resolve` that writes it,
    and the line the operator appends outside the session only where this guard can write no handoff slot for it (its own
    hook command names no start path, or the session's process cannot be told)."""
    own = _own_start()
    if own is not None and _exact_kernel_call(command, own) and os.path.basename(_exact_words(command)[4]) in _NO_START_SCRIPTS:
        return
    names = _scripts_run(command, _kernel_names(), "scripts")
    if not names:
        return
    writer = ""
    if own is not None:
        preflight = f"`{_accepted_command(own, _PREFLIGHT)}`, followed by its arguments, the start path being the one UCG's guard hook command names"
        writer = f"Here that step's call is `{_accepted_command(own, _DECISION_WRITER)}`, followed by its arguments"
    else:
        preflight = f"preflight ({_PREFLIGHT}), typed in a terminal outside the session"
    if _pin_reads_broken(_pinned_common_dir()):
        hands_off = own is not None and _session_process() is not None
        way_out = (
            "the pin library reads this repository's pin pair (its two pin copies and their pin histories) as "
            "broken, so a launch writes a new pin over it only where the step log holds a broken-state ruling no "
            f"launch has consumed. The way out: {BROKEN_PIN_WAY_OUT}: "
            f"{resolve_step('broken-state-ruling', _pinned_common_dir(), hands_off)}. "
            + (f"{writer}. " if hands_off else "")
            + f"Then run {preflight}."
        )
    else:
        way_out = (
            f"The way out: run {preflight}, whose segment launch, due while no segment record holds a completed "
            "launch, writes a new segment record."
            + (f" Where a step of `/ucg-resolve` is asked for, {writer[0].lower()}{writer[1:]}." if writer and _DECISION_WRITER in names else "")
        )
    _deny(
        f"UltraCode-Goal guard, rule {_KERNEL_FORM_RULE}: refusing this Bash command, because it runs the kernel script "
        f"{', '.join(names)} on this repository, which a segment launch pinned, and no segment folder under "
        f"{_segments_folder(_pinned_common_dir())} holds a readable segment record with a start path, so the guard "
        "cannot tell the kernel start form its kernel calls run in, and it refuses them rather than keep 8.0.0's "
        "rules. A folder with no record, or with one that cannot be read, is no segment's. "
        + _digit_pairs_text(command)
        + _expansion_text(command)
        + way_out[0].upper()
        + way_out[1:]
        + " "
        + _two_guards_text(command)
        + _message_way("a kernel script")
    )


def _kernel_start_gate(command: str) -> None:
    """Refuse a Bash command that runs a top-level kernel script in any form but the kernel start form, on a
    repository where that form is in force, printing the accepted command. On a pinned repository where no segment
    folder holds a readable record with a start path, fail closed (_no_start_gate)."""
    if _pinned_common_dir() is None:
        return
    start = _kernel_start()
    if start is None:
        _no_start_gate(command)
        return
    if _exact_kernel_call(command, start):
        return
    names = _scripts_run(command, _kernel_names(), "scripts")
    if names:
        ways = []
        others = [name for name in names if name != _REARM]
        if others:
            accepted = "; or ".join(f"`{_accepted_command(start, name)}`" for name in others)
            ways.append(f"run {accepted}, followed by its arguments")
        if _REARM in names:
            # rearm.py waits for a word the operator types; no tool call of the session starts it.
            ways.append(
                f"{_REARM} is no call for the session: the operator types `{_rearm_command()}` in a terminal "
                "outside the session"
            )
        _deny(
            f"UltraCode-Goal guard, rule {_KERNEL_FORM_RULE}: refusing this Bash command, because it runs the "
            f"kernel script {', '.join(names)} in a form other than the kernel start form, on this repository, which "
            "a segment launch pinned. Here a kernel script runs only as a command of its own, one simple command: "
            "the recorded start path, then -I -S -B, then the script's path in this skill's scripts folder, then "
            "its arguments, with nothing before or after it (no assignment, wrapper, pipe, redirection, other "
            "statement or substitution). "
            + _digit_pairs_text(command)
            + _expansion_text(command)
            + f"The way out: {'; and '.join(ways)}. "
            + _two_guards_text(command)
            + _message_way("a kernel script")
        )


# --- Handoff slots ------------------------------------------------------------------
# A kernel script needs the session it runs in, and only this hook's input names it. So when the guard lets through a
# kernel call, in the kernel start form, of a script that takes a slot (_HANDOFF_SCRIPTS), it writes that input's
# session id, tool call id and agent id to one record, the handoff slot, whose name is its key: the pid and the start
# time of the `claude` process CLAUDE_PID names in the guard's own environment, and the hash of the command's words
# from the script path onward (command_hash, fenced above). The script the call starts builds the same key from the
# process it runs under and its own command line, takes the slot and removes it (take_handoff, lib/ucg_records.py).
#
# A slot nobody took counts for HANDOFF_FRESH_SECONDS. While one is there, a second call with the same key is refused:
# the two scripts could not be told apart by it. A slot past that time is replaced. Reading the slot and writing it are
# one step for two guards at once, under a lock on `runs/handoff.lock`, which lies beside the folder and not in it.
#
# Where the guard can write no slot (CLAUDE_PID names no live process, the hook input holds no session id, the folder
# cannot be written), it lets the call through, as it always has: a script that needs the slot then refuses, and its
# refusal names the ways out.
_HANDOFF_SCRIPTS = ("run_launch.py", "resolve_write.py", _PREFLIGHT, "remediation_commit.py")
_UTC_FORMAT = "%Y-%m-%dT%H:%M:%SZ"
# The call being decided, when it is one that takes a slot: the hook event, and its words from the script path onward.
_handoff_calls: list[tuple[dict, list[str]]] = []


def _handoff_words(command: str) -> list[str] | None:
    """The words of `command` from the script path onward when it is a kernel call, in the kernel start form on a
    pinned repository, of a script that takes a handoff slot; None for any other command. Where no segment folder
    holds a readable record with a start path, the form is the one _no_start_gate lets through, on the start path the
    guard's own hook command names."""
    if _pinned_common_dir() is None:
        return None
    start = _kernel_start() or _own_start()
    if start is None or not _exact_kernel_call(command, start):
        return None
    words = _exact_words(command)[4:]
    return words if os.path.basename(words[0]) in _HANDOFF_SCRIPTS else None


def _session_process() -> Process | None:
    """The live process CLAUDE_PID names in the guard's own environment; None where it names none, or the process
    table cannot be read."""
    try:
        return process_entry(int(os.environ.get("CLAUDE_PID", "")))
    except (ValueError, ProcessTableError):
        return None


def _hand_off(event: dict, words: list[str]) -> None:
    """Write the handoff slot of the kernel call `words`, which the guard lets through, or refuse the call while a
    fresh slot of the same key is there."""
    claude, session_id = _session_process(), event.get("session_id")
    if claude is None or not isinstance(session_id, str) or not session_id:
        return
    identity = {"pid": claude.pid, "start_time": claude.start_time, "command_hash": command_hash(words)}
    try:
        slot = record_path("handoff-slot", _pinned_common_dir(), **identity)
        slot.parent.mkdir(parents=True, exist_ok=True)
        with _handoff_lock(slot.parent):
            held = fresh_handoff(slot, HANDOFF_FRESH_SECONDS)
            if held is not None:
                _deny_unconsumed(os.path.basename(words[0]), held, event.get("tool_use_id"))
            names = {name: event.get(name) for name in ("session_id", "tool_use_id", "agent_id")}
            written_at = datetime.now(timezone.utc).strftime(_UTC_FORMAT)
            _write_slot(slot, {"schema": 1, **names, **identity, "written_at": written_at})
    except OSError as error:
        _note(f"UltraCode-Goal guard: no handoff slot written for this kernel call ({error}).")


@contextlib.contextmanager
def _handoff_lock(folder: Path):
    """Hold the lock of the slots folder `folder` for the body of a `with`; another guard that holds it is waited for."""
    flags = os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_CLOEXEC  # only ever locked, so nothing in it is written over
    lock = os.open(folder.with_name(folder.name + ".lock"), flags, 0o600)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield
    finally:
        os.close(lock)


def _write_slot(slot: Path, record: dict) -> None:
    """Write `record` as the slot at `slot`, in place of one past its time or a file that holds none. The script that
    takes it starts once the guard has ended, so it meets the slot whole; a slot cut off part-way reads as none."""
    slot.unlink(missing_ok=True)
    handle = os.open(slot, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_CLOEXEC, 0o600)
    with os.fdopen(handle, "a", encoding="utf-8") as out:
        out.write(json.dumps(record) + "\n")


def _deny_unconsumed(script: str, held: dict, tool_use_id: object) -> NoReturn:
    """Refuse the call of `script`, whose tool call id is `tool_use_id` and whose key the fresh slot `held` has. A slot that
    holds that very id is the one another guard wrote as it let this call through, a moment before: two guards judge each
    call then, so no wait ends it, and the deny names the way out the RED of a story start gives there."""
    if isinstance(tool_use_id, str) and tool_use_id and held.get("tool_use_id") == tool_use_id:
        _deny(
            f"UltraCode-Goal guard, rule {_HANDOFF_RULE}: refusing this Bash command, because another UCG guard let this very call "
            f"of the kernel script {script} through a moment before and wrote its handoff slot. Two guards judge each call here, "
            "and each refuses what the other let through, as in a linked worktree whose own .claude/settings.local.json holds UCG "
            "hook commands other than those of the main checkout's file, since Claude Code runs the hooks of both. Made again, "
            f"the call meets the same. The way out is the operator's: {TWO_GUARDS_WAY_OUT}. `{_rearm_command()}`, typed in that "
            f"worktree in a terminal outside the session, names the two files. The section \"{_TWO_GUARDS_SECTION}\" of UCG's "
            f"documentation, <{_TWO_GUARDS_ADDRESS}>, says which entries to take out."
        )
    age = datetime.now(timezone.utc) - datetime.fromisoformat(held["written_at"])
    left = int(HANDOFF_FRESH_SECONDS - age.total_seconds()) + 1
    _deny(
        f"UltraCode-Goal guard, rule {_HANDOFF_RULE}: refusing this Bash command, because the guard let the same call "
        f"of the kernel script {script} through from this Claude Code process at {held['written_at']}, and the handoff "
        "slot it wrote then, by which that call's script learns its session, is still there: no script took it yet. "
        "The way out: run it again, once the call before it has ended, or, where no script takes that slot, in about "
        f"{left} seconds, when it stops counting."
    )


# --- Attended steps -----------------------------------------------------------------
# resolve_write.py records an operator's decision, so its call is an attended step: the operator answers in the session
# that makes it. On a repository a segment launch pinned, the guard refuses that call, in the kernel start form, before it
# writes the call's handoff slot, where it comes from a session the operator does not answer in (_attended_step_refusal):
#   - an agent (G-attended-step-01): the hook input holds an agent_id, whatever its value but null;
#   - a headless run (G-attended-step-02): a run record or a launch entry of the current segment whose mode is headless
#     names the session, by its id or by its `claude` process, whether the run is open or ended;
#   - a run in mid-story (G-attended-step-03): the session's run (run_of) is open, and the story it started last has no
#     outcome on record, or the tip records, where one of them does not read, do not tell whether it has one.
# In this order, since the way out of the last one, the end of the run, would leave a headless session refused. No other
# call is asked about.
#
# The same rules hold where no segment folder holds a readable record with a start path, a state in which the guard lets
# that call through too (_no_start_gate). There no segment is known to be the current one, so a headless run of any segment
# refuses the session, and a run record or a run-history chain that does not read, which may hide such a run, refuses it
# under the same rule (G-attended-step-02). The way out each deny names there is a new Claude Code session, never the end
# of the run, since the guard refuses the call that ends one.
#
# Where the records of the runs themselves do not read and a start path is on record, the rule on a run in mid-story does
# not hold: a session whose run record is lost, or cannot be listed, is in no run, and whether a run is open is not known
# while the run-history chain does not read. The one on a headless run then goes by the run records or the chain, whichever
# still reads. Stated
# limits, none of them refused:
#   - a headless session that is no UCG run: no field of its hook input marks it;
#   - a headless session whose first launch said it was attended;
#   - a session that launched a second run without `run_launch.py --end`: its first run may be in mid-story still, but only
#     the latest run is the session's (run_of), and `--end` ends no other;
#   - the model of an attended run's session, once that session ended the run;
#   - a script the session writes and then runs, whose call of resolve_write.py the guard does not see.
# That last call records nothing, since it gets no handoff slot. What the others record, the next segment launch and the
# close of the Epic list, as they do each write since the last pin (launch_steps.step_log_since).
_DECISION_WRITER = "resolve_write.py"
_AGENT_RULE = "G-attended-step-01"
_HEADLESS_RULE = "G-attended-step-02"
_MID_STORY_RULE = "G-attended-step-03"
# What the functions below read that the ucg_records copy does not hold, each as the kernel writes it: the mode of a
# headless run (run_launch.py), and of lib/ucg_records.py the reason of the end a launch writes of a run whose process is
# gone, the highest schema read of a tip record's entries, two kinds of them with the key of a story's outcome, and the
# keys of the count of failed rounds and of the stop of a start, with the reason of a stop at a record that does not read.
_HEADLESS_MODE = "headless"
_SESSION_GONE = "session-gone"
_TIP_SCHEMA = 1
_STORY_START_ENTRY = "story-start"
_CLOSING_ENTRY = "closing"
_STORY_OUTCOME = "story_outcome"
_FAILED_ROUNDS = "failed_rounds"
_FAILED_ROUND_STOP = "failed_round_stop"
_UNREADABLE_STOP = "unreadable-record"


class _TipUnread(Exception):
    """A tip record of a run's segments that does not read: the message names it and says why."""


class _RunsUnread(Exception):
    """A run record or the run-history chain that does not read, where no segment is known to be the current one: the
    message names each."""


def _attended_step_gate(event: dict, words: list[str]) -> None:
    """Refuse the kernel call `words`, on the hook input `event`, where it runs resolve_write.py outside an attended
    step."""
    if os.path.basename(words[0]) != _DECISION_WRITER:
        return
    start = _kernel_start()
    reason = _attended_step_refusal(
        _pinned_common_dir(), start or _own_start(), event, _session_process(), recorded=start is not None
    )
    if reason is not None:
        _deny(reason)


def _attended_step_refusal(
    common_dir: str, start: str, hook_input: dict, process: Process | None, *, recorded: bool = True
) -> str | None:
    """Why a call of resolve_write.py with the hook input `hook_input`, from the session whose `claude` process is
    `process` (None where it cannot be told), is refused on the repository whose git common dir is `common_dir`; None
    where it is let through. `start` is the start path of the command a deny prints: the recorded one, or, where no
    segment record holds one (`recorded` false), the one the guard's own hook command names."""
    this_call = f"this call is `{_accepted_command(start, _DECISION_WRITER)}`, followed by its arguments"
    no_end = "since the guard lets through no call that ends a run while no segment record holds a start path"

    def refused(rule: str, case: str) -> str:
        return (
            f"UltraCode-Goal guard, rule {rule}: refusing this Bash command, because it runs {_DECISION_WRITER}, which "
            f"records an operator's decision, an attended step, and {case}"
            + ("" if recorded or rule == _MID_STORY_RULE else f" Where that session has a run open, a new Claude Code session answers, {no_end}; {this_call}.")
        )

    if hook_input.get("agent_id") is not None:
        return refused(
            _AGENT_RULE,
            "the call comes from a subagent or a workflow agent: its hook input carries an agent_id, which a call the "
            "main session makes itself does not. The way out: the main session of an attended window answers, and makes "
            "this call itself.",
        )
    try:
        headless = _headless_run(common_dir, hook_input, process, recorded)
    except _RunsUnread as unread:
        return refused(
            _HEADLESS_RULE,
            f"whether this session is a headless run's cannot be told: {unread}. No segment record holds a start path here, "
            "so a run of any segment counts. The way out: make readable what does not read, or move it away, in a terminal "
            "outside the session; an attended session then answers.",
        )
    if headless is not None:
        segment = f"a run of {'the current' if recorded else 'the'} segment{',' if recorded else ''} {headless.get('segment')}"
        return refused(
            _HEADLESS_RULE,
            f"this session is a headless run's: {headless.get('run_id')}, {segment}, is on record with mode headless, and "
            "stays so after it has ended. The way out: an attended session answers, one that no headless run"
            f"{' of this segment' if recorded else ''} names.",
        )
    run = _open_run(common_dir, hook_input, process)
    if run is None:
        return None
    new_session = f"The way out: answer from a new Claude Code session, {no_end}; there {this_call}."
    try:
        unclosed = _unclosed_story(_run_entries(common_dir, run))
    except _TipUnread as unread:
        ways = (
            "The way out: answer from a new Claude Code session. `run_launch.py --end` reads the same records, so it may "
            "refuse to end the run until they read."
        )
        return refused(
            _MID_STORY_RULE,
            f"this session counts as in mid-story: its run {run['run_id']} is open, and whether the story it started last "
            f"has an outcome on record cannot be told: {unread}. {ways if recorded else new_session}",
        )
    if unclosed:
        ways = (
            "The way out: end the run with `run_launch.py --end`, or answer from a new Claude Code session. The whole call "
            f"that ends it is `{_accepted_command(start, 'run_launch.py')} --end`, which puts the story's outcome on record; "
            "make this call again after it."
        )
        return refused(
            _MID_STORY_RULE,
            f"this session is in mid-story: its run {run['run_id']} is open, and {unclosed}, the story it started last, "
            f"has no outcome on record. {ways if recorded else new_session} A cleared or a resumed session is no new one.",
        )
    return None


def _headless_run(common_dir: str, hook_input: dict, process: Process | None, recorded: bool) -> dict | None:
    """A run record or a launch entry of the current segment whose mode is headless and that names the session. A record
    that does not read and a chain that does not read say nothing, and the other of the two still counts; a launch looks
    for such a run too (run_launch.py's _named_headless), and refuses where the chain does not read. Where no segment record holds a start path (`recorded` false), one of
    any segment, since none is known to be the current one; and there it raises _RunsUnread where none is found and a
    record or the chain does not read, since that one may name the session."""
    segment = _current_record(common_dir).parent.name if recorded else None
    records, unread = {}, []
    folder = record_path("run-record", common_dir, run_id="any").parent
    try:
        records = {run_id: read_run_record(common_dir, run_id) for run_id in _run_ids(common_dir)}
    except OSError as error:
        unread.append(f"the run records in {folder} cannot be listed ({error})")
    unread += [f"the run record {folder / f'{run_id}.json'} does not read" for run_id, run in records.items() if run is None]
    chain = _run_log("run-history", common_dir)
    if chain is None:
        unread.append(f"the run-history chain {record_path('run-history', common_dir)} does not read")
    for run in [*records.values(), *_launches(chain or [])]:
        if run is None or run.get("mode") != _HEADLESS_MODE or (recorded and run.get("segment") != segment):
            continue
        if _names_session(run, hook_input, process):
            return run
    if unread and not recorded:
        raise _RunsUnread("; ".join(unread))
    return None


def _open_run(common_dir: str, hook_input: dict, process: Process | None) -> dict | None:
    """The run the session belongs to (run_of) while it has not ended for that session, as lib/ucg_records.py's run_ended
    tells it: the end a launch wrote because the run's process was gone, or could not be told, is none for the session the
    record names by its id, which goes on. None, too, where the run-history chain does not read, since whether the run
    ended is not known then."""
    run, chain = run_of(common_dir, hook_input, process), _run_log("run-history", common_dir)
    if run is None or chain is None:
        return None
    ends = [entry.get("reason") for entry in chain if entry.get("entry") == RUN_END_ENTRY and entry.get("run_id") == run["run_id"]]
    resumed = run["session_id"] == hook_input.get("session_id")
    return None if any(not resumed or reason != _SESSION_GONE for reason in ends) else run


def _run_entries(common_dir: str, run: dict) -> list[dict]:
    """Every entry of the run `run` in the tip records of its segment and of each later one, the latest last, as
    lib/ucg_records.py's run_entries reads them, but for the story starts its previous_story passes over (_stopped_unread).
    Raises _TipUnread where one of those does not read, where they cannot be listed, and where the run record names no
    segment."""
    folder, entries = record_path("tip-record", common_dir, segment_id="any").parent, []
    if not isinstance(run.get("segment"), str):
        raise _TipUnread(f"the run record of {run['run_id']} names no segment")
    try:
        names = sorted(name for name in os.listdir(folder) if name.endswith(".jsonl"))
    except FileNotFoundError:
        return []
    except OSError as error:
        raise _TipUnread(f"the tip records in {folder} cannot be listed ({error})") from None
    for name in names:
        segment = name.removesuffix(".jsonl")
        if not _START_CHECK_SEGMENT.fullmatch(segment) or segment < run["segment"]:
            continue
        tip = folder / name
        try:
            held = log_entries(read_regular(tip), lambda entry: None, lambda text: None)
        except (OSError, ValueError) as error:
            raise _TipUnread(f"the tip record {tip} does not read ({error})") from None
        if any(entry["schema"] > _TIP_SCHEMA for entry in held):
            raise _TipUnread(f"the tip record {tip} does not read (a newer UCG release wrote an entry of it)")
        entries += [entry for entry in held if entry.get("run_id") == run["run_id"] and not _stopped_unread(entry)]
    return entries


def _stopped_unread(entry: dict) -> bool:
    """Whether `entry` is that of a story start a record that did not read stopped, as lib/ucg_records.py's _stopped_unread
    tells it: such a start opened no story."""
    stop = entry.get(_FAILED_ROUND_STOP)
    return entry.get(_FAILED_ROUNDS, entry) is None and isinstance(stop, dict) and stop.get("reason") == _UNREADABLE_STOP


def _unclosed_story(entries: list[dict]) -> str | None:
    """The story the latest story start among `entries`, a run's own (_run_entries), names, while no closing entry after
    it carries that story's outcome, as lib/ucg_records.py's previous_story tells it: one that holds a reason carries
    none, since a launch wrote it. None where there is no story start."""
    starts = [index for index, entry in enumerate(entries) if entry.get("entry") == _STORY_START_ENTRY]
    if not starts:
        return None
    story = entries[starts[-1]].get("story")
    own = [entry for entry in entries[starts[-1] :] if entry.get("entry") == _CLOSING_ENTRY and entry.get("reason") is None]
    closed = [entry.get(_STORY_OUTCOME) for entry in own]
    return None if any(isinstance(held, dict) and held.get("story") == story for held in closed) else story


# --- UCG's records ------------------------------------------------------------------
# On a repository a segment launch pinned, the guard takes its run values (the protected branches, the
# implementation-artifacts folder, TEA's test-artifacts root, the `git` path) from the current segment's record under
# the state root, and finds that state root through pin copy 1 in `<git common dir>/ucg/`; rearm.py takes the armed
# checkout and the skill root from the same record. A record a session wrote would hand them its own values (a
# protected-branch list without `main`, a later segment's record, a pin copy naming another state root), so on such a
# repository, whatever its segment folders hold, the guard refuses (G-protected-record-01) a session's write under the
# state root (the folder pin copy 1 names, and the one the resolver gives) and under `<git common dir>/ucg/`, where a
# call names either itself, as a session names one by mistake. A command that reaches either without naming it, by
# mistake or not, is not seen (the stated limits below); against a spelling built to get around it the rule is best
# effort, and a script the session writes and then runs is not seen at all. It reads a path as the latch rule reads
# the latch: the path as spelled,
# against the call's working folder, with `~`, the home and working-folder spellings and brace expansion read as the
# store rule reads them, and its links resolved where they exist when the call is checked. And a name on its own
# counts, as the latch's file name does, wherever it stands as a path piece (_record_names): the state root's own
# folder name, the repository key, and the names of the files UCG keeps in `<git common dir>/ucg/` that a project file
# is unlikely to carry (_COMMON_DIR_NAMES). It reads a word in the spellings of a closed list only, each as bash reads
# it: plain text; single and double quotes; backslash escapes; `$'...'`, its escapes decoded and its text ending at
# its first NUL (_decode_ansi_c), and `$"..."`, read as a double-quoted word (_quote_readings); line continuations,
# the command read as written and with each one taken out (_joined_lines); the `~` forms; brace lists and sequences,
# with a sign on either end and on the step and zero padding (_brace_sequence); and the globs `*`, `?`, `**` and bracket
# expressions, with `[!...]`, `[^...]` and the POSIX classes (_glob_part). A `**` is any run of folders, as `globstar`
# reads it, those led by a dot too in every command, but one that counts as a program's own on the closed list of
# _star_marks, a run of folders none led by a dot; a `*` git reads in a pathspec crosses `/` and a `**` there every
# folder led by a dot but the work tree's own `.git` (_GIT_STAR, _GIT_STAR_MOVED); and an escaped `\*` is a literal
# on the same closed list (_star_marks, _reaches_through_stars). In a command that may hand text to a shell, each word
# is read a second time as that shell reads it, its quotes removed and its globs then matched (_hands_text_to_a_shell,
# _inner_words), and the text that shell runs is read as a command of its own, _PAYLOAD_DEPTH levels down
# (_shell_payloads, _unread_hand_off). Every other
# spelling counts as a path built at run time: extglob patterns, parameter, arithmetic, command and process
# substitution, aliases and functions, and history expansion. It refuses:
#   - a Write, Edit, MultiEdit or NotebookEdit call whose path lies under either folder, or holds one of those names;
#   - a Bash command, other than one kernel call in the kernel start form, with a segment that names a path under
#     either folder, or holds one of those names, where a command bash runs names it (_named_by_bash), a read
#     included: bash has more ways to bind a name, run text as code or carry a path on to another command than any
#     list of reads could rule out. A segment no command bash runs names it in, as the one lexer that follows bash
#     (_bash_lex) reads the command (the name inside quotes, after an escape or in a comment), is let through, unless
#     it stands in a heredoc body, which bash hands to a command; a command the lexer does not read exactly is refused.
#     A heredoc body a known interpreter other than a shell runs (_HEREDOC_INTERPRETER) is read for the paths it
#     names, not for a change of what the commands after it run.
# A Monitor call's command is a Bash command to the guard (_monitor_as_bash). Reading stays open through the Read,
# Grep and Glob tools, which the guard leaves alone. Stated limits, as for the recall store:
#   - a command on a folder above them is not seen: moving or removing the checkout, the git common dir, the state
#     root's base (`~/.ultracode-goal`) or its `repos` folder (`rm -rf ~/.ultracode-goal/repos`), or copying a folder
#     over one of them; with the state root inside the checkout, `git clean -fdx` or `git stash --all`;
#   - a search that walks into them, but for one whose glob spells one of their names as above, is not seen
#     (`find . -name '*.json' -delete` from the checkout);
#   - a script the session writes and then runs is not seen;
#   - a path a program builds at run time (`rm -rf "$(git rev-parse --git-common-dir)/ucg"`, from a variable, from
#     what it reads, from an archive's members, from the contents of a folder it copies whole) is not seen, and a path
#     spelled in a way outside the closed list above counts as one;
#   - a path that spells neither kept folder nor one of those names (a relative path after a `cd` into a folder above
#     them, or below a folder an option names (`env -C ~`, `tar -C ~`), that does not spell the key (a glob in its
#     place, say); a `..` or a glob after a link that leads into them; a `pin-history.jsonl` or `run-history.jsonl`
#     with no `/` in front, outside the kept folders) is not seen, though a path from `/` or `~` with a glob in place
#     of the key still counts;
#   - a tool the guard does not read the command or path of (any tool but Bash, Monitor and the four file tools above)
#     is not seen.
_RECORDS_RULE = "G-protected-record-01"
_RECORD_WRITERS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})
# The state root's own folder name, `<key>` in `<base>/repos/<key>`: a hex digest of the git common dir.
_REPOSITORY_KEY = re.compile(r"[0-9a-f]{16}")
# The files UCG keeps in `<git common dir>/ucg/` whose names count on their own: a pin-history copy and the
# run-history chain, each only as a path's last pieces, after a `/` (`ucg/pin-history.jsonl`, `./run-history.jsonl`),
# since a text that is no path carries the bare name (a commit message, a note on UCG's records), and pin copy 1 with
# the two folders it stands in where the common dir is a main checkout's `.git`, since a project's own files and texts
# carry `pin.json` (a fixture, a test's data) and even `<git common dir>/ucg/pin.json` (a note on UCG's records), but
# not `.git/ucg/pin.json`. A bare name, with no `/` in front, still counts where the call's working folder is a kept
# folder: the path it spells lies under it.
_COMMON_DIR_NAMES = (
    "/" + RECORD_KINDS["pin-history-copy"][1],
    "/" + RECORD_KINDS["run-history"][1],
    str(common_dir_home(".git") / RECORD_KINDS["pin-copy-1"][1]),
)


@functools.lru_cache(maxsize=1)
def _record_folders() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """The folders the records rule keeps on the pinned repository, each as a deny names it with its forms as written
    and with its links resolved, folded: the state root (the folder pin copy 1 names, and the one the resolver gives)
    and `<git common dir>/ucg`."""
    common_dir = _pinned_common_dir()
    folders = []
    pinned = _pinned_location(common_dir)
    if pinned is not None:
        folders.append(str(pinned[0]))
    try:
        folders.append(str(state_root(common_dir)))
    except StateRootError:
        pass
    folders.append(str(common_dir_home(common_dir)))
    return tuple((folder, _roots(folder)) for folder in dict.fromkeys(folders))


@functools.lru_cache(maxsize=1)
def _record_names() -> tuple[tuple[str, str], ...]:
    """The names that count on their own (the section comment above), each with the folder a deny names it under: the
    name of each state root's own folder that reads as a repository key, and _COMMON_DIR_NAMES."""
    ucg = str(common_dir_home(_pinned_common_dir()))
    names: list[tuple[str, str]] = []
    for folder, _forms in _record_folders():
        key = os.path.basename(folder.rstrip("/\\"))
        if folder != ucg and _REPOSITORY_KEY.fullmatch(key):
            names.append((key, folder))
    names += [(name, ucg) for name in _COMMON_DIR_NAMES]
    return tuple(dict.fromkeys(names))


@functools.lru_cache(maxsize=1)
def _history_files() -> tuple[tuple[str, tuple[str, ...]], ...]:
    """The files of `<git common dir>/ucg/` whose names count on their own after a `/` (_COMMON_DIR_NAMES), each as the
    folder a deny names it under and its path in each form, for a glob that spells its name (_glob_spells)."""
    ucg = str(common_dir_home(_pinned_common_dir()))
    names = [name for name in _COMMON_DIR_NAMES if name.startswith("/")]
    return tuple((ucg, tuple(root + _fold(name.replace("/", os.sep)) for root in _roots(ucg))) for name in names)


# Which `*` of a command bash globs, for the records rule (_star_marks). Bash globs a `*` that stands unquoted and
# unescaped in a word of a command it runs, and reads a `*` after a backslash outside quotes as a literal. A `*` in
# quotes, or in a heredoc body, bash hands on as text, and the program it hands it to may glob it as it pleases: the
# own `**` of many programs crosses a folder led by a dot by default, as bash's does with `dotglob` on. So a `*` keeps
# bash's reading but on a closed list of forms:
#   - one bash hands to git, in quotes or after a backslash in an argument of any git command, plain or not, but a
#     message (`-m`, `--message`): git globs it as its pathspecs read a `*` (_GIT_STAR), crossing `/` and every
#     folder led by a dot, as git 2.47.3 does in `git clean -x`, `git stash -u`, `git add` and `git ls-files`, but a
#     folder named `.git`, which git's own walk skips; where a `--work-tree` or `--git-dir` option, a `-C` but one
#     that names the call's own checkout or a folder inside it by a literal path (_git_folder: git then reads its
#     pathspecs from that folder), a `core.worktree` setting or a `GIT_DIR`, `GIT_WORK_TREE` or `GIT_COMMON_DIR`
#     assignment moves the work tree or the repository, that one too (_GIT_STAR_MOVED);
#   - one in quotes in an argument of a simple command whose program is one of _GLOB_PROGRAMS, whose own `**` crosses
#     no folder led by a dot by default, or in git's message, or in the body, under a quoted delimiter, of a heredoc
#     handed to one of _GLOB_INTERPRETERS, an interpreter that is not a shell, what that interpreter then does being a
#     stated limit, counts as a program's own glob (_PROGRAM_STAR), and one after a backslash outside quotes in an
#     argument of a program that globs none of its arguments (_LITERAL_PROGRAMS) as a literal (_LITERAL_STAR), only
#     where every simple command of the whole command, as the one lexer that follows bash reads it exactly
#     (_bash_lex), has as its first word a program of _GLOB_PROGRAMS, _GLOB_INTERPRETERS or _NO_CODE_PROGRAMS, which
#     run no text as code, each meeting its own conditions (_plain_program), with no here-string; none of them stands
#     in a subshell, a group, a substitution or a compound command, which the lexer does not read; and the command
#     expands no parameter outside quotes but `$?`, `$#`, `$$` and `$!`, which can carry no `*`.
# Where the lexer does not read the command exactly, every `*` of the command keeps bash's reading.
#
# The programs whose own `**` crosses no folder led by a dot by default, each checked by running it on a tree that
# holds such folders (`x.md`, `a/x.md`, `.d/x.md`, `a/.e/x.md`), with the version checked:
#   - rg, ripgrep 14.1.1: `rg --files -g '**/*.md'` and `rg -l t -g '**/x.md'` give `x.md` and `a/x.md` only, unless
#     `--hidden`, `-.` or two of `-u` and `--unrestricted` make it read what is hidden (_plain_program); it takes no
#     long option by a part of its name;
#   - echo and printf, bash 5.2's builtins: they print their arguments and glob nothing.
# Left off, since their own `**` reached `.d/x.md` and `a/.e/x.md`: git 2.47.3's pathspecs (read as above),
# prettier 3.8.3, eslint 9.39.4, markdownlint-cli2 0.19.1 and grep's `--include` (GNU grep 3.11, ugrep 7.8.4), and,
# as their patterns match names led by a dot, `find -path`, rsync, `tar --wildcards` and cp.
_GLOB_PROGRAMS = frozenset({"rg", "echo", "printf"})
# The interpreters that are not a shell whose body, under a quoted delimiter, holds their own `**`: Python's glob.glob
# (3.13.5) and Node's fs.globSync (24.21.0) give `x.md` and `a/x.md` only.
_GLOB_INTERPRETERS = re.compile(r"python(?:3(?:\.\d+)?)?|node")
# The programs that run no text as code a word of theirs holds, which may stand beside them, git among them where
# _plain_program says so. `test` and `[` are not among them: bash 5.2 runs a `$(...)` in the subscript of a `-v` or
# `-R` operand as it reads the subscript.
_NO_CODE_PROGRAMS = frozenset(
    {":", "true", "false", "cd", "pwd", "ls", "cat", "head", "tail", "wc", "sort", "uniq", "cut", "tr", "tee", "grep",
     "jq", "basename", "dirname", "date"}
)  # fmt: skip
# The programs of those lists that glob none of their arguments, where a `*` after a backslash is a literal: grep
# globs its `--include` and `--exclude` values, rg its `-g` values and git its pathspecs.
_LITERAL_PROGRAMS = (_NO_CODE_PROGRAMS - {"grep"}) | {"echo", "printf"}
# The git subcommands that run no command a word of theirs names, and the options before the subcommand git still
# reads as plain (those in _GIT_VALUE_OPTIONS take the next word as their value).
_GIT_PLAIN = frozenset(
    {"add", "blame", "branch", "cat-file", "check-ignore", "checkout", "clean", "commit", "describe", "diff", "grep",
     "log", "ls-files", "ls-tree", "mv", "notes", "reset", "restore", "rev-parse", "rm", "shortlog", "show", "stash",
     "status", "switch", "tag"}
)  # fmt: skip
_GIT_PLAIN_GLOBALS = frozenset(
    {"-C", "--no-pager", "-P", "--no-optional-locks", "--literal-pathspecs", "--glob-pathspecs",
     "--noglob-pathspecs", "--icase-pathspecs"}
)  # fmt: skip
# The options before git's subcommand that move its work tree or repository, and the settings and variables that do.
_GIT_MOVES = re.compile(r"-C|--git-dir(?:=.*)?|--work-tree(?:=.*)?", re.DOTALL)
_GIT_MOVED = re.compile(r"\bGIT_(?:DIR|WORK_TREE|COMMON_DIR)\b|core\.worktree", re.IGNORECASE)
# What makes a `-C` value more than a literal path: a `~` in front, an expansion, a glob, a brace or a backslash.
_NOT_LITERAL = re.compile(r"^~|[$`*?\[\]{}\\\ue02a-\ue02d\ue03b\ue03d]")


def _option_by_part(word: str, option: str, shortest: int) -> bool:
    """Whether `word` (`--name` or `--name=value`) names the long option `option` by its whole name or by any part of
    it at least `shortest` characters long, as a program that takes a long option by a part of its name reads it."""
    name = word.partition("=")[0]
    return len(name) >= shortest and option.startswith(name)


def _git_runs(word: str) -> bool:
    """Whether a word of a git subcommand runs a command it names, as git 2.47.3 reads `git grep`'s options: `-O` and
    `--open-files-in-pager`, by any part of its name from `--op` (`--open=<command>`), and an `O` anywhere in a
    cluster of short options (`-lO<command>`)."""
    if word.startswith("--"):
        return _option_by_part(word, "--open-files-in-pager", 4)
    return word.startswith("-") and "O" in word


def _plain_program(words: list[str]) -> bool:
    """Whether a simple command, its words as bash reads them, its first word its program, runs no text a word of it
    holds as code, and globs nothing past what its list (the comment above) says: git with a subcommand of
    _GIT_PLAIN, before it no option but those of _GIT_PLAIN_GLOBALS and `--git-dir=`, `--work-tree=`, and no word
    that runs a command (_git_runs); rg with no `--hidden`, `-.`, `--pre` or two of `-u` and `--unrestricted`; printf
    with no `-v`; sort with no `--compress-program`, which GNU sort 9.7 takes by any part of its name from `--co`;
    grep with no `--filter` (ugrep's, not checked on this machine: any part of its name from `--filt` counts); any
    other program of the lists as it stands."""
    program, rest = words[0], words[1:]
    if program == "git":
        index = 0
        while index < len(rest) and rest[index].startswith("-"):
            option = rest[index]
            if option == "-C":
                index += 2
                continue
            if option not in _GIT_PLAIN_GLOBALS and not option.startswith(("--git-dir=", "--work-tree=")):
                return False
            index += 1
        return index < len(rest) and rest[index] in _GIT_PLAIN and not any(_git_runs(word) for word in rest[index + 1 :])
    if program == "rg":
        shorts = "".join(word[1:] for word in rest if word.startswith("-") and not word.startswith("--"))
        unrestricted = shorts.count("u") + rest.count("--unrestricted")
        return "." not in shorts and unrestricted < 2 and not any(
            word == "--hidden" or word.startswith("--pre") for word in rest
        )
    if program == "printf":
        return not any(word.startswith("-v") for word in rest)
    if program == "sort":
        return not any(word.startswith("--") and _option_by_part(word, "--compress-program", 4) for word in rest)
    if program == "grep":
        return not any(word.startswith("--filt") for word in rest)
    return program in _GLOB_PROGRAMS or program in _NO_CODE_PROGRAMS or _GLOB_INTERPRETERS.fullmatch(program) is not None


def _git_word(words: list[str]) -> int | None:
    """Where git stands in a simple command's words as bash reads them: its first word past leading assignments and
    the wrappers that run the command after them (_EXEC_WRAPPERS, with their options and values), named by its name
    or a path to it; None where no git leads it."""
    index = 0
    while index < len(words) and _ANY_ASSIGNMENT.match(words[index]):
        index += 1
    while index < len(words) and words[index].rpartition("/")[2] in _EXEC_WRAPPERS:
        index += 1
        while index < len(words) and (
            words[index].startswith("-") or _ANY_ASSIGNMENT.match(words[index]) or words[index][:1].isdigit()
        ):
            index += 1
    if index < len(words) and words[index].rpartition("/")[2] == "git":
        return index
    return None


def _git_subcommand(words: list[str], git: int) -> int:
    """Where a git command's subcommand stands, past git's own options and the values of those that take the next
    word (_GIT_VALUE_OPTIONS); the end of the words where none does."""
    index = git + 1
    while index < len(words) and words[index].startswith("-"):
        index += 2 if words[index] in _GIT_VALUE_OPTIONS else 1
    return min(index, len(words))


@functools.lru_cache(maxsize=64)
def _checkout(folder: str) -> str | None:
    """The checkout `folder` stands in: the nearest folder at or above its real path that holds a `.git`; None where
    none does."""
    path = _real(os.path.abspath(folder))
    while not os.path.lexists(os.path.join(path, ".git")):
        parent = os.path.dirname(path)
        if parent == path:
            return None
        path = parent
    return path


def _in_work_tree(path: str, tree: str) -> bool:
    """Whether git's walk of the checkout `tree` can reach `path` (both real, `path` folded): it lies in it, under no
    folder named `.git`, which that walk skips."""
    top = _fold(tree).rstrip(os.sep) + os.sep
    return path.startswith(top) and ".git" not in _components(path[len(top) :])


def _git_folder(words: list[str], git: int, cwd: str) -> str | None:
    """The folder a git command reads its pathspecs from: the working folder, or the one its `-C` options name, each a
    literal path to the call's own checkout or a folder inside it, outside its `.git`; None where another `-C`, or a
    `--git-dir` or `--work-tree`, may move the work tree or the repository (_GIT_MOVES)."""
    folder = cwd
    index, end = git + 1, _git_subcommand(words, git)
    while index < end:
        word = words[index]
        if word == "-C":
            value = words[index + 1] if index + 1 < len(words) else ""
            top = _checkout(cwd)
            if top is None or _NOT_LITERAL.search(value):
                return None
            folder = os.path.abspath(os.path.join(folder, value))
            real = _real(folder)
            if real != top and not _in_work_tree(_fold(real), top):
                return None
        elif _GIT_MOVES.fullmatch(word):
            return None
        index += 2 if word in _GIT_VALUE_OPTIONS else 1
    return folder


def _git_pathspec_words(words: list[str], git: int) -> list[int]:
    """Which of a git command's words git may read as a pathspec: each after its subcommand but a message, which git
    globs not at all (the word after `-m`, `--message` or a cluster of short options ending in `m`, and the word
    `-m<message>` or `--message=<message>` itself), and a word that runs a command (_git_runs), which a shell reads."""
    found: list[int] = []
    message = False
    for index in range(_git_subcommand(words, git) + 1, len(words)):
        word = words[index]
        if message:
            message = False
            continue
        if word == "--message" or (word.startswith("-") and not word.startswith("--") and word.endswith("m")):
            message = True
        elif not word.startswith(("--message=", "-m")) and not _git_runs(word):
            found.append(index)
    return found


def _git_message_words(words: list[str], git: int) -> list[int]:
    """Which of a git command's words are a message (_git_pathspec_words)."""
    found: list[int] = []
    for index in range(_git_subcommand(words, git) + 1, len(words)):
        word = words[index]
        if word == "--message" or (word.startswith("-") and not word.startswith("--") and word.endswith("m")):
            found.append(index + 1)
        elif word.startswith(("--message=", "-m")):
            found.append(index)
    return found


# The special parameters whose value is always a number, which can carry no `*` into an unquoted expansion.
_STARLESS_PARAMETERS = re.compile(r"\$(?:[?#$!]|\{[?#$!]\})")


def _word_stars(command: str, start: int, end: int) -> tuple[list[int], list[int], bool]:
    """Read one word, `command[start:end]`, as _lex read it: where each `*` in quotes stands, where each `*` right
    after a backslash outside quotes stands, and whether the word expands a parameter outside quotes but those of
    _STARLESS_PARAMETERS."""
    quoted: list[int] = []
    escaped: list[int] = []
    expands = False
    index = start
    while index < end:
        char = command[index]
        if char == "\\":
            if command[index + 1 : index + 2] == "*":
                escaped.append(index + 1)
            index += 2
        elif char == "'":
            close = command.find("'", index + 1)
            quoted += [at for at in range(index + 1, close) if command[at] == "*"]
            index = close + 1
        elif command.startswith("$'", index):
            close = index + 2
            while close < end and command[close] != "'":
                close += 2 if command[close] == "\\" else 1
            quoted += [at for at in range(index + 2, close) if command[at] == "*"]
            index = close + 1
        elif char == '"' or command.startswith('$"', index):
            index += 2 if char == "$" else 1
            while index < end and command[index] != '"':
                if command[index] == "*":
                    quoted.append(index)
                escapes = command[index] == "\\" and command[index + 1 : index + 2] in ("$", "`", '"', "\\", "\n")
                index += 2 if escapes else 1
            index += 1
        elif char == "$" and command.startswith("${", index):
            close = command.index("}", index)
            if not _STARLESS_PARAMETERS.fullmatch(command, index, close + 1):
                expands = True
            index = close + 1
        elif char == "$" and re.match(r"[A-Za-z0-9_@*#?$!-]", command[index + 1 : index + 2]):
            if not _STARLESS_PARAMETERS.match(command, index):
                expands = True
            index += 2
        else:
            index += 1
    return quoted, escaped, expands


@functools.lru_cache(maxsize=64)
def _star_marks(text: str, cwd: str) -> str:
    """The text with each `*` git globs put as _GIT_STAR, or as _GIT_STAR_MOVED where a git command of it may move the
    work tree or the repository (_git_folder, from `cwd`), each that counts as a program's own glob as _PROGRAM_STAR, and each bash reads as a literal as _LITERAL_STAR (the comment above _GLOB_PROGRAMS); every other
    `*` as written, bash's. Each brace bash expands no group with is put as _LITERAL_OPEN or _LITERAL_CLOSE. Where the
    lexer does not read the text exactly, every `*` is bash's and every brace as written."""
    if "*" not in text and "{" not in text:
        return text
    lexemes = _bash_lex(text)
    if lexemes is None:
        return text
    plain = True
    expands = False
    escaped: list[int] = []
    programs: list[int] = []
    gits: list[int] = []
    moved = False
    heredocs: list[tuple[str, bool]] = []  # each heredoc's program and whether its delimiter is quoted, in order
    words: list[str] = []
    stars: list[tuple[list[int], list[int]]] = []  # each word's stars in quotes and after a backslash
    braces: list[int] = []  # each brace bash expands no group with
    index = 0

    def end_simple() -> None:
        nonlocal plain, moved, words, stars
        if words:
            plain = plain and _plain_program(words)
            git = _git_word(words)
            if git is not None:
                for at in _git_message_words(words, git):
                    programs.extend(stars[at][0] if at < len(stars) else ())
                for at in _git_pathspec_words(words, git):
                    gits.extend(stars[at][0] + stars[at][1])
                moved = moved or _git_folder(words, git, cwd) is None
            elif words[0] in _GLOB_PROGRAMS:
                programs.extend(at for quoted, _literal in stars[1:] for at in quoted)
            if words[0] == "rg":
                programs.extend(at for _quoted, literal in stars[1:] for at in literal)
            elif words[0] in _LITERAL_PROGRAMS:
                escaped.extend(at for _quoted, literal in stars[1:] for at in literal)
        words, stars = [], []

    while index < len(lexemes):
        lexeme = lexemes[index]
        if lexeme.kind == "body":
            program, quoted = heredocs.pop(0) if heredocs else ("", False)
            if quoted and _GLOB_INTERPRETERS.fullmatch(program):
                programs.extend(at for at in range(lexeme.start, lexeme.end) if text[at] == "*")
            if quoted and not _hands_text_to_a_shell(text):
                braces.extend(at for at in range(lexeme.start, lexeme.end) if text[at] in "{}")
            index += 1
            continue
        if lexeme.kind == "op":
            if lexeme.text in _LEX_CONTROL:
                end_simple()
                index += 1
                continue
            here_string = lexeme.text.endswith("<<<")
            plain = plain and not here_string
            target = lexemes[index + 1] if index + 1 < len(lexemes) else None
            if target is not None and target.kind == "word":
                _quoted, _literal, expanded = _word_stars(text, target.start, target.end)
                expands = expands or expanded
                braces.extend(_quoted_braces(text, target.start, target.end))
                if not here_string and lexeme.text.endswith(("<<", "<<-")):
                    raw = text[target.start : target.end]
                    heredocs.append((words[0] if words else "", any(char in raw for char in "'\"\\")))
            index += 2
            continue
        quoted, literal, expanded = _word_stars(text, lexeme.start, lexeme.end)
        expands = expands or expanded
        braces.extend(_quoted_braces(text, lexeme.start, lexeme.end))
        words.append(lexeme.text)
        stars.append((quoted, literal))
        index += 1
    end_simple()
    chars = list(text)
    git_star = _GIT_STAR_MOVED if moved or _GIT_MOVED.search(text) else _GIT_STAR
    for at in gits:
        chars[at] = git_star
    if plain and not expands:
        for at in escaped:
            chars[at] = _LITERAL_STAR
        for at in programs:
            chars[at] = _PROGRAM_STAR
    for at in braces:
        chars[at] = _LITERAL_OPEN if text[at] == "{" else _LITERAL_CLOSE
    return "".join(chars)


def _quoted_braces(command: str, start: int, end: int) -> list[int]:
    """Where each brace of one word, `command[start:end]` as _lex read it, stands in quotes or right after a
    backslash outside them, where bash expands no group with it."""
    found: list[int] = []
    index = start
    while index < end:
        char = command[index]
        if char == "\\":
            if command[index + 1 : index + 2] in ("{", "}"):
                found.append(index + 1)
            index += 2
        elif char == "'":
            close = command.find("'", index + 1)
            found += [at for at in range(index + 1, close) if command[at] in "{}"]
            index = close + 1
        elif command.startswith("$'", index):
            close = index + 2
            while close < end and command[close] != "'":
                found += [close] if command[close] in "{}" else []
                close += 2 if command[close] == "\\" else 1
            index = close + 1
        elif char == '"' or command.startswith('$"', index):
            index += 2 if char == "$" else 1
            while index < end and command[index] != '"':
                if command[index] in "{}":
                    found.append(index)
                index += 2 if command[index] == "\\" else 1
            index += 1
        else:
            index += 1
    return found


def _unmarked(text: str) -> str:
    """A marked text (_star_marks) as written."""
    return text.translate(_UNMARK)


_UNMARK = str.maketrans(
    {**{mark: "*" for mark in (_PROGRAM_STAR, _LITERAL_STAR, _GIT_STAR, _GIT_STAR_MOVED)}, _LITERAL_OPEN: "{", _LITERAL_CLOSE: "}"}
)


def _record_reach(text: str, cwd: str, homes: list[str], *, whole: bool, stars: int = 2) -> str | None:
    """The kept folder a shell word, a raw chunk of a segment or a file tool's path reaches, as the section comment
    above reads it; None when it reaches none."""
    home_key = tuple(homes)
    for folder, roots in _record_folders():
        if _word_names(text, roots, cwd, home_key, whole, stars):
            return folder
    for name, folder in _record_names():
        if _names_file_name(text, name):
            return folder
    return None


@functools.lru_cache(maxsize=1024)
def _record_match(
    segment: str, cwd: str, homes: tuple[str, ...], stars: int, inner: bool = False
) -> tuple[str, str] | None:
    """The word of one shell segment that names UCG's records and the folder it reaches; None when none does. Each
    shell word counts, then each whitespace-separated chunk of the raw text, then the segment whole (a folder spelled
    across quotes), the segment read in each of its _quote_readings. A glob's `**` is read as _under reads it with
    `stars` set: a `**` bash globs is any run of folders, those led by a dot too, and one the segment marks as bash
    not globbing it (_star_marks) is a run of folders none led by a dot. With `inner` (a command that hands text to a
    shell, _hands_text_to_a_shell), each word is read as that shell reads it too (_inner_words): its quotes removed,
    then its globs matched. A word that holds a `*` git globs is read from the folder the segment's git command reads
    its pathspecs from (_git_folder)."""
    texts = _quote_readings(segment)
    base = cwd
    if _GIT_STAR in segment:
        words = list(_words(segment))
        git = _git_word(words)
        base = (_git_folder(words, git, cwd) if git is not None else None) or cwd
    for text in texts:
        for word in _words(text):
            at = base if _GIT_STAR in word else cwd
            for form in dict.fromkeys((word, _PATHSPEC_MAGIC.sub("", word, count=1))):
                folder = _record_reach(form, at, list(homes), whole=True, stars=stars)
                if folder is not None:
                    return word, folder
        for chunk in text.split():
            folder = _record_reach(chunk, base if _GIT_STAR in chunk else cwd, list(homes), whole=False, stars=stars)
            if folder is not None:
                return chunk, folder
        for word in _inner_words(text) if inner else ():
            folder = _record_reach(word, cwd, list(homes), whole=True, stars=stars)
            if folder is not None:
                return word, folder
    for folder, roots in _record_folders():
        if _bash_names(segment, roots, base, homes, stars, inner):
            return segment.strip(), folder
    for name, folder in _record_names():
        if _names_file_name(segment, name):
            return name, folder
    for folder, roots in _record_folders():
        glob = _glob_spells(segment, cwd, roots, folder=True)
        if glob is not None:
            return glob, folder
    for folder, paths in _history_files():
        glob = _glob_spells(segment, cwd, paths, folder=False)
        if glob is not None:
            return glob, folder
    return None


def _whole_simple_commands(reading: str, text: str, spell) -> list[tuple[str, str]]:
    """Each simple command of the whole command `reading` as the one lexer that follows bash reads it, spelled as
    `spell` spells the reading (_star_marks for the records rule), with why a rule refuses it where it names what the
    rule keeps: empty, as a command bash runs. Where the lexer does not read the command exactly, each simple command
    the quote-aware reading of `text` (the reading without its heredoc data) cuts (_quoted_segments, read without its
    comments and heredoc bodies where it does not parse), its words quoted again, with the lexer's cause."""
    view = _reading_view(reading)
    if view.lexemes is not None:
        spelled = spell(reading)
        return [(spelled[start:end], "") for start, end, _simple in view.simples]
    why = (
        f"the command holds {view.cause}, which the guard does not read as bash does, so it cannot tell that no "
        "command bash runs names it"
    )
    segments = _quoted_segments(text) or _quoted_segments(_lexable(text))
    return [(shlex.join(words), why) for words in segments]


def _unread_hand_off(text: str, depth: int) -> str:
    """Why a rule refuses a command whose words it cannot read where it may hand them to a shell, empty where it can
    read them: its quoting does not parse, even without its comments and heredoc bodies, and a piece of it cut blind
    to quotes hands text to a shell (_hands_text_to_a_shell); or it is the text a shell runs `_PAYLOAD_DEPTH` levels
    down (`depth` 0) and hands text to a shell again."""
    if not text.strip():
        return ""
    parses = bool(_quoted_segments(text) or _quoted_segments(_lexable(text)))
    if not parses and _hands_text_to_a_shell(text, blind=True):
        return (
            "its quoting does not parse as bash's, even without its comments and heredoc bodies, and it may hand "
            "text to a shell, so the guard cannot read the words that shell runs"
        )
    if depth <= 0 and _hands_text_to_a_shell(text, blind=True):
        return (
            f"it hands text to a shell more than {_PAYLOAD_DEPTH} levels down (a shell's `-c`, `eval`, a here-string, "
            "a pipe into a shell, a `$(...)`, `<(...)` or `>(...)` or a backquote substitution, nested), past where the "
            "guard reads the text a shell runs"
        )
    return ""


def _payloads_below(text: str, depth: int) -> list[str]:
    """The text a shell runs in `text` (_shell_payloads), each once and none the text itself, to read `depth - 1`
    levels further down; none at `depth` 0."""
    if depth <= 0:
        return []
    return [payload for payload in dict.fromkeys(_shell_payloads(text)) if payload.strip() and payload != text]


# The magic that leads a git pathspec (`:(glob)`, `:(top,icase)`, `:!`, `:^`, `:/`), which git reads before the path.
_PATHSPEC_MAGIC = re.compile(r"^:(?:\([^)]*\)|[!^/]+:?|:)")


def _record_segment(
    command: str, cwd: str, homes: list[str], depth: int = _PAYLOAD_DEPTH, read: set[tuple[str, int]] | None = None
) -> tuple[str, str, str, str] | None:
    """The first segment of a Bash command that names UCG's records where a command bash runs names them, with the
    word that named them, the folder it reaches and why the segment is refused as _named_by_bash says it; None when
    there is none. Read as the latch rule reads a command: as written and with its line continuations taken out
    (_joined_lines), each without the heredoc bodies that are only data to their command (_without_heredoc_data), each
    segment under every separator set, then each simple command of the whole command as the lexer reads it
    (_whole_simple_commands), then the text a shell runs in it (_shell_payloads), read so in turn, `depth` levels
    down (_payload_segment). Each segment is matched with each `*` bash does not glob marked (_star_marks), and
    returned, with its word, as written. Where the command may hand text to a shell (_hands_text_to_a_shell), each
    word is read as that shell reads it too: `eval 'rm .git/"u"*/pin.json'` names pin copy 1. Where the guard cannot
    read the words a shell is handed (_unread_hand_off), the segment is the command, its word and folder empty. `read`
    holds each text already read, with its `depth`, and nothing found in it, so a text several others hold (a nested
    `$(...)`) is read once a level."""
    read = set() if read is None else read
    if (command, depth) in read:
        return None
    read.add((command, depth))
    stars = 2
    home_key = tuple(homes)

    inner = False

    def names(segment: str) -> bool:
        return _record_match(segment, cwd, home_key, stars, inner) is not None

    for reading in dict.fromkeys((command, _joined_lines(command))):
        cuts = list(_heredoc_data_cuts(reading))
        marked = _star_marks(reading, cwd)
        inner = _hands_text_to_a_shell(_cut(reading, _body_cuts(reading, _heredoc_data_cuts(reading))))
        for separators in _STORE_SEPARATOR_SETS:
            for start, segment in _split_at(separators, _cut(marked, cuts)):
                found = _record_match(segment, cwd, home_key, stars, inner)
                if found is None:
                    continue
                first, last = _heredoc_span(cuts, start, start + len(segment))
                why = _named_by_bash(reading, first, last, names, marked)
                if why is None:
                    continue
                return _unmarked(segment), _unmarked(found[0]), found[1], why
        for segment, why in _whole_simple_commands(reading, _cut(reading, cuts), lambda text: _star_marks(text, cwd)):
            found = _record_match(segment, cwd, home_key, stars, inner)
            if found is not None:
                return _unmarked(segment), _unmarked(found[0]), found[1], why
    for reading in dict.fromkeys((command, _joined_lines(command))):
        text = _cut(reading, _body_cuts(reading, _heredoc_data_cuts(reading)))
        unread = _unread_hand_off(text, depth)
        if unread:
            return command, "", "", unread
        for payload in _payloads_below(text, depth):
            found = _record_segment(payload, cwd, homes, depth - 1, read)
            if found is not None:
                return found
    return None


def _record_folders_named() -> str:
    """The folders the records rule keeps, as a deny names them."""
    return " and ".join(folder for folder, _forms in _record_folders())


# What a deny of the records rule says of a glob, where the word that reached a folder holds a `*`.
_RECORDS_GLOB_SAID = (
    " A `**` counts as crossing folders led by a dot, such as `.git`, as bash's does with `dotglob` on and as the own "
    "`**` of many programs does (prettier, eslint, markdownlint-cli2, grep's `--include`, `find -path`, rsync, tar, "
    "cp). git reads a `*` of its pathspecs itself, in quotes or after a backslash in an argument after its subcommand "
    "but a message: there a `*` crosses `/` and a `**` crosses folders led by a dot, but the work tree's own `.git` "
    "unless `--work-tree`, `--git-dir`, `-C` (but to this checkout or a folder inside it, by a literal path), "
    "`core.worktree`, `GIT_DIR`, `GIT_WORK_TREE` or `GIT_COMMON_DIR` moves it. A `*` counts as a program's own glob, whose `**` crosses none, only in quotes in an argument of rg (with no "
    "`--hidden`, `-.` or two of `-u` and `--unrestricted`), echo or printf, in git's message (`-m`, `--message`), or "
    "in the body, under a quoted delimiter, of a heredoc handed to python or node, and only where every simple command "
    "of the command is led by one of those, by git with a subcommand that runs no command, or by a program that runs "
    "no text as code (cd, ls, cat, head, tail, wc, sort, uniq, cut, tr, tee, grep, jq and the like, but not test or "
    "`[`), with no assignment, here-string, subshell, group, substitution or compound command, and no parameter "
    "expanded outside quotes but `$?`, `$#`, `$$` and `$!`; it still counts where it spells a kept path. An escaped "
    "`\\*` is a literal under the same conditions, in an argument of a program that globs none of its own (not grep, "
    "rg, git or find). Name the folders a glob is to search (`npx prettier --check 'docs/**/*.md'`), or hand the "
    "program a folder it walks itself (`npx prettier --check .`)."
)


def _records_deny(what: str, why: str | None = None, glob: bool = False) -> NoReturn:
    because = f" That segment is refused because {why}." if why else ""
    globs = _RECORDS_GLOB_SAID if glob else ""
    _deny(
        f"UltraCode-Goal guard, rule {_RECORDS_RULE}: refusing {what}, a folder UCG keeps this repository's records in "
        f"(they are under {_record_folders_named()}), on this repository, which a segment launch pinned.{because}{globs} "
        "The guard and UCG's scripts take their run values from those records, and the guard cannot tell from a "
        "command's text all that bash does with a path it names, so it refuses any tool call that names them where "
        "bash runs a command on the name, a Bash or Monitor command that only reads them included: UCG's kernel "
        "scripts, in the kernel start form, and the operator in a terminal outside the session write there. The way "
        f"out: to read a record, {_READ_WAY}. Where the command "
        "only carries text that names them (a commit message, a pull request's body, a script), write that text "
        "with the Write tool and pass the file (`git commit -F <file>`, `gh pr create --body-file <file>`, "
        "`python3 <file>`); to change a source file that names them, use the Edit tool."
    )


def _bash_records_gate(event: dict) -> None:
    """Refuse a Bash command that could write UCG's records on a pinned repository (the section comment above)."""
    _records_gate(event)


def _records_gate(event: dict) -> None:
    """Refuse a tool call that could write UCG's records on a pinned repository (the section comment above)."""
    if _pinned_common_dir() is None:
        return
    tool_name = event.get("tool_name")
    tool_input = event.get("tool_input")
    if not isinstance(tool_input, dict) or (tool_name != "Bash" and tool_name not in _RECORD_WRITERS):
        return
    cwd = _event_cwd(event)
    homes = _home_dirs()
    try:
        if tool_name == "Bash":
            command = tool_input.get("command")
            if not isinstance(command, str) or not command:
                return
            starts = {start for start in (_kernel_start(), _own_start()) if start is not None}
            if any(_exact_kernel_call(command, start) for start in starts):
                return
            found = _record_segment(command, cwd, homes)
            if found is not None:
                segment, word, folder, why = found
                if not word:
                    _deny(
                        f"UltraCode-Goal guard, rule {_RECORDS_RULE}: refusing this Bash command on this repository, "
                        f"which a segment launch pinned, because {why}: whether it reaches a folder UCG keeps this "
                        f"repository's records in ({_record_folders_named()}) cannot be told. The guard and UCG's "
                        "scripts take their run values from those records. The way out: run the text a shell is to "
                        "run as a command of its own, with its quotes closed, or write it to a file with the Write "
                        "tool and pass the file (`git commit -F <file>` for a commit message)."
                    )
                _records_deny(
                    f"this Bash command, because its segment {_shown(segment)} names {_shown(word)}, which reaches "
                    f"{folder}",
                    why,
                    "*" in word,
                )
            return
        for key, value in _tool_inputs(tool_name, tool_input):
            folder = _record_reach(value, cwd, homes, whole=True)
            if folder is not None:
                _records_deny(f"this {tool_name} call, because its {key} {value!r} reaches {folder}")
    except _TooManyLookups:
        _deny(
            f"UltraCode-Goal guard, rule {_RECORDS_RULE}: refusing this {tool_name} call, because whether it reaches "
            f"a folder UCG keeps this repository's records in ({_record_folders_named()}) cannot be told in bounded "
            f"time: a path it names takes more than {_MAX_LONG_LOOKUPS:,} lookups to resolve. The way out: name the "
            "files by shorter paths, without such links."
        )


def _json_kind(value: object) -> str:
    """The JSON name of a decoded value's type, for a deny reason."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object" if isinstance(value, dict) else type(value).__name__


def main() -> None:
    """Decide on one tool call, and end with exit 0 (allow) or 2 (deny) only.

    An error raised anywhere while deciding, one no narrower catch below
    handles, denies the call and names the error. Without this catch the hook
    exits 1 with no decision, which Claude Code reads as no objection unless
    the hook entry carries `"onFailure": "block"`, and the call runs
    unchecked. What the guard cannot catch itself (an interpreter that cannot
    start, an error before this code runs, a timeout) is left to that setting.
    """
    try:
        _decide()
    except Exception as exc:  # noqa: BLE001  fail closed on the unforeseen
        detail = " ".join(str(exc).split())[:160]
        _deny(
            "UltraCode-Goal guard: refusing this tool call, because the guard "
            f"raised an error while deciding on it ({type(exc).__name__}: "
            f"{detail}), so the call was not checked and is refused (failing "
            "closed) rather than let through unchecked. The error is the "
            "guard's, not the call's: report it, with the call that met it."
        )


# The tool whose call starts a shell command as Bash does (Claude Code 2.1.314 on runs PreToolUse hooks on it): its
# tool_input holds that command under `command`, or a WebSocket to watch under `ws`, which starts no shell.
_MONITOR = "Monitor"


def _monitor_as_bash(event: dict) -> dict:
    """The event as the guard decides on it: a Monitor call whose tool_input holds a string `command` read as a Bash
    call of that command, so every rule a Bash command meets meets it (the protected branch, the kernel form, the
    records, the hook files, the store, the latch and the rest); any other event, a Monitor call with no command
    included, as it came."""
    tool_input = event.get("tool_input")
    if event.get("tool_name") == _MONITOR and isinstance(tool_input, dict) and isinstance(tool_input.get("command"), str):
        return dict(event, tool_name="Bash")
    return event


def _decide() -> None:
    # Below Python 3.15, where Python spells file names in a codec other than UTF-8, the guard starts itself again in
    # UTF-8 mode before it reads anything. Where that start cannot run, such a codec garbles every path the guard
    # reads or compares: every call is refused, whatever it is, before anything is read.
    _run_in_utf8_mode()
    problem = encoding_problem()
    if problem is not None:
        _deny(
            "UltraCode-Goal guard: refusing this tool call, because it could not start itself again in Python's "
            f"UTF-8 mode, and {problem}."
        )
    _start_check()
    event = _read_event()
    if not isinstance(event, dict):
        # A JSON value that is not an object: no tool name, input or cwd can
        # be read from it, so whether the call it stands for is safe cannot
        # be told.
        _deny(
            "UltraCode-Goal guard: refusing this tool call, because the hook "
            f"event on stdin is a JSON {_json_kind(event)}, not an object, so "
            "the call it describes cannot be read, and it is refused (failing "
            "closed) rather than let through unchecked."
        )
    event = _monitor_as_bash(event)
    _judged_events.append(event)

    # UCG's records, on a pinned repository: a file tool's call here, before every other gate; a Bash command below,
    # after the gates on hook scripts and kernel calls, so a deny there names its own rule.
    if event.get("tool_name") != "Bash":
        _records_gate(event)

    cwd = event.get("cwd")
    impl = _impl_artifacts(cwd)

    # Cross-Session Recall gate runs for EVERY tool name, before the Bash-only
    # git logic below. It either denies (and exits) or returns to let the rest
    # of the guard proceed unchanged.
    _mem_gate(event, impl)

    if event.get("tool_name") != "Bash":
        _allow()

    tool_input = event.get("tool_input") or {}
    if not isinstance(tool_input, dict):
        # A tool_input that holds no command (null, an empty array) is the
        # empty input it always was; any other non-object cannot be read.
        _deny(
            "Commit/push guard: refusing this Bash command, because its "
            f"tool_input is a JSON {_json_kind(tool_input)}, not an object, so "
            "the command cannot be read for a `git commit` or `git push`, and "
            "it is refused (failing closed) rather than let past the "
            "protected-branch, tests-ran, freshness, empty-index, intent-to-add "
            "and un-skip checks."
        )
    command = tool_input.get("command") or ""
    if not isinstance(command, str):
        _allow()
    _hook_script_gate(command)
    _kernel_start_gate(command)
    _bash_records_gate(event)
    words = _handoff_words(command)
    if words is not None:
        _attended_step_gate(event, words)
        _handoff_calls.append((event, words))

    try:
        verbs, unknown = _classify(command)
    except Exception as exc:  # noqa: BLE001  fail closed on the unforeseen
        # A crash would exit non-zero, which the client reads as no decision,
        # letting the command past every git gate. A command the guard
        # cannot read is refused instead, as a segment it cannot lex is read
        # toward the deny.
        _deny(
            "Commit/push guard: refusing this Bash command, because reading it "
            f"for a `git commit` or `git push` failed ({type(exc).__name__}): "
            "whether it runs one cannot be told, so it is refused (failing "
            "closed) rather than let past the protected-branch, tests-ran, "
            "freshness, empty-index, intent-to-add and un-skip checks. Run it as "
            "shorter, plainer commands."
        )
    if not verbs:
        _allow()
    try:
        _git_write_gates(cwd, verbs, unknown)
    except Exception as exc:  # noqa: BLE001  fail closed on the unforeseen
        # The checks read files and ask git, and an input none of them was
        # written for (a NUL byte in a test-file path the checklist lists)
        # raised out of them: the hook exited with no decision, and the
        # command went past every check still to run. It is refused instead.
        detail = " ".join(str(exc).split())[:160]
        _deny(
            f"Commit/push guard: refusing this `git {'/'.join(sorted(verbs))}`, "
            f"because checking it raised an error ({type(exc).__name__}: {detail}), "
            "so the protected-branch, tests-ran, freshness, empty-index, "
            "intent-to-add and un-skip checks could not all run, and it is "
            "refused (failing closed) rather than let through unchecked. Fix "
            "what the error names, then run it again."
        )


def _git_write_gates(cwd: str | None, verbs: set[str], unknown: list[str]) -> NoReturn:
    """The checks a Bash command that commits or pushes must pass: the
    protected branch for either verb, then, for a commit, the tests-ran
    marker, its freshness, a staged index, an index with no intent-to-add
    entry and the un-skip proof. Each one denies; a command that passes them
    all is allowed."""
    hint = _unknown_hint(unknown)

    protected = _protected_branches()
    branch = _current_branch(cwd)

    if branch is not None and branch in protected:
        _deny(
            f"Protected-branch guard: refusing `git {'/'.join(sorted(verbs))}` "
            f"on '{branch}'. UltraCode-Goal commits one green story per commit "
            f"on an epic branch ('{_epic_branch_prefix()}<id>'), "
            f"never on {protected}. Switch to the epic branch first.",
            hint,
        )

    if "commit" in verbs:
        impl = _impl_artifacts(cwd)
        story = _current_story(impl)
        marker = (impl / f".tests-ran-{story}") if (impl and story) else None
        # Same impl-artifacts dir and same story id as the marker, on purpose:
        # one resolution path, so the two files cannot drift apart.
        baseline = (impl / f".baseline-{story}") if (impl and story) else None
        if marker is None or baseline is None or not marker.is_file():
            target = str(marker) if marker else "<impl-artifacts>/.tests-ran-<story>"
            _deny(
                "Tests-ran guard: refusing `git commit` \u2014 no tests-ran marker "
                f"for the current story ({story or 'unknown'}). Run the story's "
                f"test/lint/build to green and write {target} before committing. "
                "Commit only at a verified-green story boundary."
                + ("" if story else _gone_checkout_note(impl)),
                hint,
            )
        _marker_freshness_gate(marker, baseline)
        if not _staged_index_nonempty(cwd):
            _deny(
                "Empty-index guard: refusing `git commit` \u2014 the staged index is "
                "empty (or could not be read), so this commit would capture no "
                "work. Stage this story's paths in a prior, SEPARATE tool call "
                "(`git add <this story's paths>`), then commit as a second, "
                "distinct tool call. `git commit -a` and commit-time pathspecs "
                "are unsupported inside a story loop: the guard evaluates the "
                "command string before it runs, so anything they would stage "
                "does not exist yet at that point.",
                hint,
            )
        marked = _intent_to_add_entries(cwd)
        if marked is None:
            _deny(
                "Intent-to-add guard: refusing `git commit`, because the index "
                "could not be read for intent-to-add entries (`git add -N`), so "
                "whether this commit would leave one out cannot be told. Failing "
                "closed. Check that git can read this repository's index, then "
                "commit.",
                hint,
            )
        if marked:
            _deny(
                "Intent-to-add guard: refusing `git commit`, because the index "
                "holds intent-to-add entries (`git add -N`) for "
                f"{', '.join(f'`{path}`' for path in marked)}. A commit leaves "
                "such an entry out while the index keeps it (over a path HEAD "
                "holds, it deletes HEAD's file), and its staged content reads as "
                "an empty file. Stage each one the story ships "
                "(`git add -- <path>`) in a prior, SEPARATE tool call. A mark on "
                "a path HEAD already holds is cleared the same way, staging the "
                "file in place, since moving it aside would stage its deletion. "
                "For a new file the story will not ship, move it aside into the "
                "story's `.scratch-<story_id>/` folder, run `git add -- <path>`, "
                "which clears its entry, then move it back, where it is untracked "
                "again (delete it only when nothing needs it). Then commit as a "
                "second, distinct tool call.",
                hint,
            )
        _unskip_gate(cwd, story)

    _allow()


if __name__ == "__main__":
    main()
