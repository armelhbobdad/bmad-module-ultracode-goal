/**
 * UCG on native Windows: the installer's refusal.
 *
 * UCG 9.0.0 does not run on native Windows yet, so `install` and `update`
 * refuse there: each calls `refuse()` as the first thing its action does,
 * when `isNativeWindows()` holds, before the first prompt and before it reads
 * or writes anything in the project. The CLI starts no version check there,
 * so it prints no update notice; `status`, `uninstall`, `--version` and
 * `--help` work as elsewhere, except that where `status` or `uninstall` would
 * tell the user to run `install` or `update`, it prints `NOT_YET` and
 * `WAYS_OUT`, the refusal's first two sentences, in their place.
 *
 * The words are the kernel scripts' refusal, word for word as
 * `skills/ultracode-goal/scripts/lib/native_windows.py` holds them, with one
 * sentence more: an 8.x install already in the project was not changed.
 *
 * The refusal's platform test is `isNativeWindows()`, which compares Node's
 * own `process.platform` with the value it takes on native Windows, and which
 * `install`, `update`, the CLI's version check and the hints of `status` and
 * `uninstall` call: no command reads the platform from a flag, an environment
 * variable or a file, and nothing under `lib/` tests it. WSL reads as `linux`
 * and is not refused.
 */

// The issue tracker package.json names under bugs, where to say that native Windows is needed.
const ISSUE_TRACKER = 'https://github.com/armelhbobdad/bmad-module-ultracode-goal/issues';

// The refusal's first sentence: why it refuses.
const NOT_YET = 'UCG 9.0.0 does not run on native Windows yet, because nobody could try it there.';

// The refusal's second sentence: the ways out.
const WAYS_OUT =
  'Ways out: stay on the last 8.x release, or install it with `npx bmad-module-ultracode-goal@8 install`, ' +
  "which on native Windows needs Git for Windows by Claude Code's documentation and was not tried there " +
  'either; or work in WSL, where Claude Code runs its Linux build, not tried either.';

const REFUSAL = `UltraCode-Goal: ${NOT_YET} ${WAYS_OUT} To say that native Windows is needed, open an issue at ${ISSUE_TRACKER}.`;

const UNCHANGED = 'An 8.x install already in this project was not changed.';

/** Whether Node runs on native Windows. */
function isNativeWindows() {
  return process.platform === 'win32';
}

/** Print the refusal on stderr and exit 1. */
function refuse() {
  console.error(`${REFUSAL} ${UNCHANGED}`);
  process.exit(1);
}

module.exports = { ISSUE_TRACKER, NOT_YET, WAYS_OUT, REFUSAL, UNCHANGED, isNativeWindows, refuse };
