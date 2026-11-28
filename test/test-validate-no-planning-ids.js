/**
 * Tests for tools/validate-no-planning-ids.js
 *
 * `npm run validate:em-dash` runs this tool with --strict after the em dash
 * check, in npm test and in the required em-dash job of quality.yaml, and
 * .husky/commit-msg runs it on the message a commit is about to carry. These
 * tests pin each rule with a case it refuses and a case it lets through, the
 * module's own words it must let through, the files whose added lines it
 * does not read, the merge commits it reads, the pull request's title, body
 * and head branch name it reads on a pull request only, and the base-branch
 * fallback.
 *
 * The pure helpers are called directly; the exit-code tests drive the tool
 * against throwaway git repositories through its --root and --base flags.
 * Every id here is invented.
 */

const assert = require('node:assert');
const { spawnSync, execFileSync } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const REPO = path.join(__dirname, '..');
const TOOL = path.join(REPO, 'tools', 'validate-no-planning-ids.js');
const HOOK = path.join(REPO, '.husky', 'commit-msg');
const { idsInText, findIdsInMessage, idsInAddedLine, isExempt, findAddedIds, cleanMessage } = require(TOOL);
const PACKAGE = JSON.parse(fs.readFileSync(path.join(REPO, 'package.json'), 'utf8'));
const QUALITY = fs.readFileSync(path.join(REPO, '.github', 'workflows', 'quality.yaml'), 'utf8');

let passed = 0;
let failed = 0;
const tmpRoots = [];

function test(name, fn) {
  try {
    fn();
    passed += 1;
    console.log(`\u001B[32m✓\u001B[0m ${name}`);
  } catch (error) {
    failed += 1;
    console.log(`\u001B[31m✗\u001B[0m ${name}`);
    console.log(`  ${error.message}`);
  }
}

/** Environment for git and the tool: no CI or pull request markers, no inherited repository. */
function cleanEnv(extra = {}) {
  const env = { ...process.env };
  for (const key of [
    'GITHUB_ACTIONS',
    'GITHUB_BASE_REF',
    'GITHUB_HEAD_REF',
    'GITHUB_EVENT_NAME',
    'GITHUB_EVENT_PATH',
    'GITHUB_STEP_SUMMARY',
    'CI',
    'EM_DASH_BASE',
    'GIT_DIR',
    'GIT_INDEX_FILE',
    'GIT_WORK_TREE',
    'GIT_COMMON_DIR',
  ]) {
    delete env[key];
  }
  return {
    ...env,
    GIT_AUTHOR_NAME: 'Test',
    GIT_AUTHOR_EMAIL: 'test@example.com',
    GIT_COMMITTER_NAME: 'Test',
    GIT_COMMITTER_EMAIL: 'test@example.com',
    GIT_CONFIG_NOSYSTEM: '1',
    ...extra,
  };
}

function write(root, files) {
  for (const [rel, body] of Object.entries(files)) {
    const full = path.join(root, rel);
    fs.mkdirSync(path.dirname(full), { recursive: true });
    fs.writeFileSync(full, body);
  }
}

function git(root, args, options = {}) {
  return execFileSync('git', ['-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null', ...args], {
    cwd: root,
    env: cleanEnv(),
    encoding: 'utf8',
    stdio: 'pipe',
    ...options,
  });
}

function commitAll(root, message) {
  git(root, ['add', '-A']);
  git(root, ['commit', '-q', '-m', message]);
}

function tmpDir(prefix) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), prefix));
  tmpRoots.push(dir);
  return dir;
}

/**
 * A repository whose `main` holds `base` files, with a branch named
 * `branch` checked out on top of it.
 */
function makeRepo(base, branch = 'feature') {
  const root = tmpDir('vnpi-');
  git(root, ['init', '-q', '-b', 'main']);
  write(root, base);
  commitAll(root, 'base');
  git(root, ['switch', '-q', '-c', branch]);
  return root;
}

function run(root, flags = ['--strict', '--base', 'main'], env = {}) {
  const result = spawnSync(process.execPath, [TOOL, '--root', root, ...flags], { encoding: 'utf8', env: cleanEnv(env) });
  return { status: result.status, out: result.stdout + result.stderr };
}

/** The environment of a pull_request run whose payload holds `pr`. */
function pullRequestEnv(pr, headRef) {
  const dir = tmpDir('vnpi-event-');
  const file = path.join(dir, 'event.json');
  fs.writeFileSync(file, JSON.stringify({ action: 'edited', pull_request: pr }));
  const env = { GITHUB_ACTIONS: 'true', GITHUB_EVENT_NAME: 'pull_request', GITHUB_EVENT_PATH: file };
  if (headRef !== undefined) env.GITHUB_HEAD_REF = headRef;
  return env;
}

const BASE = {
  'skills/demo/SKILL.md': '# Demo\n',
  'docs/page.md': 'A clean page.\n',
};

const ids = (text) => idsInText(text);

// --- The rule for messages, titles, bodies and branch names ---

test('an Epic number is refused, an Epic without one passes', () => {
  assert.deepStrictEqual(ids('fix: close Epic 61'), ['Epic 61']);
  assert.deepStrictEqual(ids('chore: drop the epic-61 notes'), ['epic-61']);
  assert.deepStrictEqual(ids('Epics 61 and 62'), ['Epics 61']);
  assert.deepStrictEqual(ids('ultracode/epic-61'), ['epic-61']);
  assert.deepStrictEqual(ids('fix(formalize): read the checked Epic’s own TEA files'), []);
  assert.deepStrictEqual(ids("fix(formalize): read the checked Epic's own TEA files"), []);
  assert.deepStrictEqual(ids('feat(gate): pass --epic-level for the Epic roll-up'), []);
  assert.deepStrictEqual(ids('docs: the run branch is ultracode/epic-<n>'), []);
});

test('an Epic number behind a flag, an underscore or a typographic space or dash is refused', () => {
  assert.deepStrictEqual(ids('run with --epic=61'), ['epic=61']);
  assert.deepStrictEqual(ids('def test_epic_61_reads():'), ['epic_61']);
  assert.deepStrictEqual(ids('close Epic\u00A061'), ['Epic\u00A061']);
  assert.deepStrictEqual(ids('close Epic\u201061'), ['Epic\u201061']);
  assert.deepStrictEqual(ids('build story\u201061-1'), ['story\u201061-1']);
  assert.deepStrictEqual(ids('the epic_num key and an Epic-level gate'), []);
});

test('a typographic dash inside an id joins it as a hyphen does', () => {
  assert.deepStrictEqual(ids('build Story 61\u20131'), ['Story 61\u20131']);
  assert.deepStrictEqual(ids('meets FR\u201399 and fr\u201199'), ['FR\u201399', 'fr\u201199']);
  assert.deepStrictEqual(ids('a SHA\u2013256 digest'), []);
});

test('an Epic number never reaches across a line break', () => {
  assert.deepStrictEqual(
    findIdsInMessage('fix: one line per Epic\n2 stories were read').map((f) => f.line),
    [],
  );
});

test('a story number is refused, a story counted in a run passes', () => {
  assert.deepStrictEqual(ids('feat: build story 61-1'), ['story 61-1']);
  assert.deepStrictEqual(ids('Story 61.1 is done'), ['Story 61.1']);
  assert.deepStrictEqual(ids('stories 61-1 and 61-2'), ['stories 61-1']);
  assert.deepStrictEqual(ids('read story `61-2` first'), ['story `61-2']);
  assert.deepStrictEqual(ids('pass --story 61-1 to the gate'), ['story 61-1']);
  assert.deepStrictEqual(ids('fix(execute): stop before spawning story 2'), []);
  assert.deepStrictEqual(ids('feat: bound a run with --max-stories 1'), []);
  assert.deepStrictEqual(ids('fix(resume): read the story file of a story that moved'), []);
});

test('a story key is refused, a version or a date before a slug passes', () => {
  assert.deepStrictEqual(ids('fix: 61-1-sample-story stops early'), ['61-1-sample-story']);
  assert.deepStrictEqual(ids('feat/61-1-sample-story'), ['61-1-sample-story']);
  assert.deepStrictEqual(ids('write .baseline-61-1-sample-story first'), ['61-1-sample-story']);
  assert.deepStrictEqual(ids('docs/post-release-2-3-0-tidy'), []);
  assert.deepStrictEqual(ids('docs/changelog-2-1-0-narrative'), []);
  assert.deepStrictEqual(ids('docs/roadmap-2026-11-update'), []);
  assert.deepStrictEqual(ids('notes from 2026-11-28-review'), []);
  assert.deepStrictEqual(ids('release/bot/v8.1.2-46011802183-1'), []);
  assert.deepStrictEqual(ids('fix: count 1-2 rounds per story'), []);
});

test('a lettered story key is refused, a bare lettered range is not', () => {
  assert.deepStrictEqual(ids('fix: 61-1a-sample-story stops early'), ['61-1a-sample-story']);
  assert.deepStrictEqual(ids('feat/61-12bc-sample-story'), ['61-12bc-sample-story']);
  assert.deepStrictEqual(ids('retries every 1-5s'), []);
  assert.deepStrictEqual(ids('an inserted 61-1a with no slug'), []);
});

test('a two-part version before a word reads as a story key, one with dots passes', () => {
  assert.deepStrictEqual(ids('chore/memory-bmad-6-11-notes'), ['6-11-notes']);
  assert.deepStrictEqual(ids('chore/memory-bmad-6.11-notes'), []);
  // So does a range with a unit before a word, the cost of reading lettered keys.
  assert.deepStrictEqual(ids('a 2-3x-faster scan'), ['2-3x-faster']);
});

test('a character class is no story key', () => {
  assert.deepStrictEqual(ids('accept fp-[0-9a-f]{7} labels'), []);
  assert.deepStrictEqual(ids('reject [^0-9a-f] and keep [0-9a-fA-F] or [1-9a-z]'), []);
});

test('a capitalised id with a hyphen and a number is refused', () => {
  assert.deepStrictEqual(ids('feat: meet FR-99'), ['FR-99']);
  assert.deepStrictEqual(ids('fix: answer OQ-9 and R-9'), ['OQ-9', 'R-9']);
  assert.deepStrictEqual(ids('test: cover AC-9 and NFR-9'), ['AC-9', 'NFR-9']);
  assert.deepStrictEqual(ids('per AD-9, keep it'), ['AD-9']);
  assert.deepStrictEqual(ids('the UNIT-1 case'), ['UNIT-1']);
  assert.deepStrictEqual(ids('see FR-2.1'), ['FR-2']);
  assert.deepStrictEqual(ids('(SM-9)'), ['SM-9']);
});

test('the allow list lets public names of the same shape through', () => {
  assert.deepStrictEqual(ids('read the file as UTF-8, not UTF-16'), []);
  assert.deepStrictEqual(ids('a PEP-723 script header'), []);
  assert.deepStrictEqual(ids('pin the action by its SHA-256 and SHA-1 digest'), []);
  assert.deepStrictEqual(ids('dates in ISO-8601'), []);
  assert.deepStrictEqual(ids('per RFC-9110, and CVE-2026-1234 is fixed'), []);
  assert.deepStrictEqual(ids('the 127.0.0.1 case and the TEST-NET-1 twin'), []);
  assert.deepStrictEqual(ids('fixes GHSA-2c8m-7xq4-9v3q and CWE-79'), []);
  assert.deepStrictEqual(ids('a NET-1 alone is an id'), ['NET-1']);
});

test('seven capitals, a lower-case prefix or a word with no number is no id', () => {
  assert.deepStrictEqual(ids('ABCDEFG-1 is no id'), []);
  assert.deepStrictEqual(ids('the AC-keyed table'), []);
  assert.deepStrictEqual(ids('an AC-<n> heading'), []);
  assert.deepStrictEqual(ids('x86-64 runners'), []);
});

test('a family id in capitals glued to its number is refused, a longer word is not', () => {
  assert.deepStrictEqual(ids('meets FR99 and OQ9'), ['FR99', 'OQ9']);
  assert.deepStrictEqual(ids('RV32I and RV64GC cores, an SM2x board'), []);
  assert.deepStrictEqual(ids('AC9 and R9 are not families'), []);
});

test('a family id in lower case is refused, as a branch or a test name writes it', () => {
  assert.deepStrictEqual(ids('fix/fr-99-gate-rounds'), ['fr-99']);
  assert.deepStrictEqual(ids('rename test_fr_99_reads'), ['fr_99']);
  assert.deepStrictEqual(ids('fix/gate-2-rounds'), []);
  assert.deepStrictEqual(ids('load_1 and pad-1'), []);
});

test("the module's own words pass", () => {
  for (const subject of [
    'fix(gate): give a moved AC a form',
    "fix(formalize): read the checked Epic's own TEA files where TEA writes them",
    'feat(gate): an AC-keyed table',
    'fix(execute): commit a story at green, one story at a time',
    'docs: run an Epic to its Definition-of-Done',
    'fix(resume): stop on a re-entry story whose escalation is still open (#281)',
    'release: bump to v8.1.2',
    'Merge pull request #305 from owner/release/bot/v8.1.2-46011802183-1',
    'Changelog: none (contributor tooling only)',
    'Co-Authored-By: Someone <noreply@example.com>',
  ]) {
    assert.deepStrictEqual(ids(subject), [], subject);
  }
});

test('findIdsInMessage: reports each line that carries an id, with its number', () => {
  const findings = findIdsInMessage('feat: clean subject\n\nBuilds story 61-1.\nAlso FR-99 and epic-61.\n');
  assert.deepStrictEqual(
    findings.map((f) => [f.line, f.tokens]),
    [
      [3, ['story 61-1']],
      [4, ['FR-99', 'epic-61']],
    ],
  );
});

test("in a merge commit's subject the owner's login is not read, the branch is", () => {
  assert.deepStrictEqual(findIdsInMessage('Merge pull request #9 from SAY-5/fix-demo-page\n\nfeat(demo): add a page'), []);
  assert.deepStrictEqual(
    findIdsInMessage('Merge pull request #9 from owner/ultracode/epic-61').map((f) => f.tokens),
    [['epic-61']],
  );
  // Only GitHub's own subject line: the same words in a body are read.
  assert.deepStrictEqual(
    findIdsInMessage('feat: a subject\n\nMerge pull request #9 from SAY-5/x').map((f) => f.tokens),
    [['SAY-5']],
  );
});

// --- The rule for added lines ---

test('idsInAddedLine: refuses a family id only', () => {
  assert.deepStrictEqual(idsInAddedLine('meets FR-99 and NFR-9'), ['FR-99', 'NFR-9']);
  assert.deepStrictEqual(idsInAddedLine('decided in AD-9, asked in OQ-9, per LIM-9 and INV-9'), ['AD-9', 'OQ-9', 'LIM-9', 'INV-9']);
  for (const fine of [
    'the UNIT-1 and INT-1 test ids',
    'licensed BSD-3',
    'the module numbers its criteria AC-1, AC-2',
    'read as UTF-8',
    'story 61-1 and Epic 61', // the message rule's shapes are not read on a line
    'fr-99 in lower case',
    'XFR-99 is a longer word',
  ]) {
    assert.deepStrictEqual(idsInAddedLine(fine), [], fine);
  }
});

test('isExempt: tests fixtures folders, the own tests and CHANGELOG.md', () => {
  assert.strictEqual(isExempt('test/fixtures/sample.json'), true);
  assert.strictEqual(isExempt('skills/ultracode-goal/scripts/tests/fixtures/plan/prd.md'), true);
  assert.strictEqual(isExempt('test/test-validate-no-planning-ids.js'), true);
  assert.strictEqual(isExempt('CHANGELOG.md'), true);
  assert.strictEqual(isExempt('test/test-validate-no-em-dash.js'), false);
  assert.strictEqual(isExempt('skills/ultracode-goal/scripts/tests/test_gate.py'), false);
  assert.strictEqual(isExempt('docs/fixtures/page.md'), false);
  assert.strictEqual(isExempt('skills/demo/CHANGELOG.md'), false);
});

test('findAddedIds: counts new-file line numbers across hunks, skips removed lines and exempt files', () => {
  const diff = [
    'diff --git a/skills/a.md b/skills/a.md',
    '--- a/skills/a.md',
    '+++ b/skills/a.md',
    '@@ -2,0 +3,2 @@',
    '+clean',
    '+meets FR-99',
    '@@ -9 +10 @@',
    '-old NFR-9 gone',
    '+new NFR-9 line',
    'diff --git a/test/fixtures/plan.md b/test/fixtures/plan.md',
    '--- a/test/fixtures/plan.md',
    '+++ b/test/fixtures/plan.md',
    '@@ -1,0 +2 @@',
    '+invented FR-99',
    'diff --git a/CHANGELOG.md b/CHANGELOG.md',
    '--- a/CHANGELOG.md',
    '+++ b/CHANGELOG.md',
    '@@ -1,0 +2 @@',
    '+generated FR-99 entry',
  ].join('\n');
  assert.deepStrictEqual(
    findAddedIds(diff).map((f) => `${f.file}:${f.line}:${f.tokens}`),
    ['skills/a.md:4:FR-99', 'skills/a.md:10:NFR-9'],
  );
});

test('findAddedIds: reads a name with a space or one git quotes', () => {
  const diff = [
    'diff --git a/docs/a b.md b/docs/a b.md',
    '--- a/docs/a b.md\t',
    '+++ b/docs/a b.md\t',
    '@@ -0,0 +1 @@',
    '+meets FR-99',
    String.raw`diff --git "a/docs/t\tab.md" "b/docs/t\tab.md"`,
    '--- /dev/null',
    String.raw`+++ "b/docs/t\tab\303\251.md"`,
    '@@ -0,0 +1 @@',
    '+meets NFR-9',
    String.raw`diff --git "a/test/fixtures/q\"x.md" "b/test/fixtures/q\"x.md"`,
    '--- /dev/null',
    String.raw`+++ "b/test/fixtures/q\"x.md"`,
    '@@ -0,0 +1 @@',
    '+invented FR-99',
  ].join('\n');
  assert.deepStrictEqual(
    findAddedIds(diff).map((f) => `${f.file}:${f.line}:${f.tokens}`),
    ['docs/a b.md:1:FR-99', 'docs/t\tab\u00E9.md:1:NFR-9'],
  );
});

test('findAddedIds: an added line that starts with "++ " is not a file header', () => {
  const diff = [
    'diff --git a/skills/a.md b/skills/a.md',
    '--- a/skills/a.md',
    '+++ b/skills/a.md',
    '@@ -1,0 +1,2 @@',
    '+++ b/test/fixtures/x.md',
    '+meets FR-99',
  ].join('\n');
  assert.deepStrictEqual(
    findAddedIds(diff).map((f) => `${f.file}:${f.line}`),
    ['skills/a.md:2'],
  );
});

// --- The commit-msg hook's message ---

test('cleanMessage: drops comment lines and everything from the scissors line on', () => {
  const text = [
    'feat: a clean subject',
    '',
    '# On branch ultracode/epic-61',
    '# ------------------------ >8 ------------------------',
    '+meets FR-99 in the diff below',
  ].join('\n');
  assert.deepStrictEqual(findIdsInMessage(cleanMessage(text, ['#'], '')), []);
  assert.deepStrictEqual(findIdsInMessage(cleanMessage('feat: a clean subject\n; On branch ultracode/epic-61\n', [';'], '')), []);
  // With commit.cleanup verbatim or scissors, git keeps a comment line in the commit, so it is read.
  assert.deepStrictEqual(
    findIdsInMessage(cleanMessage('feat: subject\n# meets FR-99\n', ['#'], 'verbatim')).map((f) => f.tokens),
    [['FR-99']],
  );
  assert.deepStrictEqual(
    findIdsInMessage(
      cleanMessage(
        'feat: subject\n# meets FR-99\n# ------------------------ >8 ------------------------\n# On branch ultracode/epic-61\n',
        ['#'],
        'scissors',
      ),
    ).map((f) => f.tokens),
    [['FR-99']],
  );
});

function runMessageFile(cwd, message, flags = ['--strict']) {
  const file = path.join(tmpDir('vnpi-msg-'), 'COMMIT_EDITMSG');
  fs.writeFileSync(file, message);
  const result = spawnSync(process.execPath, [TOOL, ...flags, '--message-file', file], { encoding: 'utf8', env: cleanEnv(), cwd });
  return { status: result.status, out: result.stdout + result.stderr };
}

test('--message-file refuses a message that carries an id, and names the line', () => {
  const root = makeRepo(BASE);
  const refused = runMessageFile(root, 'feat: build story 61-1\n\nMeets FR-99.\n');
  assert.strictEqual(refused.status, 1, refused.out);
  assert.match(refused.out, /commit message line 1: story 61-1/);
  assert.match(refused.out, /commit message line 3: FR-99/);
  assert.match(refused.out, /reword it and commit again/);
  const clean = runMessageFile(root, 'feat(gate): give a moved AC a form\n');
  assert.strictEqual(clean.status, 0, clean.out);
});

test('--message-file reads only the message, never the branch it is committed on', () => {
  const root = makeRepo(BASE, 'ultracode/epic-61');
  const template = [
    'fix(gate): read the trail once',
    '',
    '# Please enter the commit message for your changes.',
    '# On branch ultracode/epic-61',
    '',
  ].join('\n');
  const result = runMessageFile(root, template);
  assert.strictEqual(result.status, 0, result.out);
});

test('--message-file follows core.commentChar', () => {
  const root = makeRepo(BASE, 'ultracode/epic-61');
  git(root, ['config', 'core.commentChar', ';']);
  const result = runMessageFile(root, 'fix(gate): read the trail once\n; On branch ultracode/epic-61\n');
  assert.strictEqual(result.status, 0, result.out);
  const hashed = runMessageFile(root, 'fix(gate): read the trail once\n# not a comment here: epic-61\n');
  assert.strictEqual(hashed.status, 1, hashed.out);
});

test('--message-file without --strict reports and exits 0; a missing file exits 2', () => {
  const root = makeRepo(BASE);
  const report = runMessageFile(root, 'feat: meets FR-99\n', []);
  assert.strictEqual(report.status, 0, report.out);
  assert.match(report.out, /FR-99/);
  const missing = spawnSync(process.execPath, [TOOL, '--strict', '--message-file', path.join(root, 'nope')], {
    encoding: 'utf8',
    env: cleanEnv(),
  });
  assert.strictEqual(missing.status, 2, missing.stdout + missing.stderr);
});

const hasSh = process.platform !== 'win32' && spawnSync('sh', ['-c', 'exit 0']).status === 0;

test('.husky/commit-msg runs the rule on the message file git hands it', () => {
  assert.ok(fs.existsSync(HOOK), '.husky/commit-msg exists');
  assert.match(fs.readFileSync(HOOK, 'utf8'), /node tools\/validate-no-planning-ids\.js --strict --message-file "\$1"/);
  if (!hasSh) return;
  const file = path.join(tmpDir('vnpi-hook-'), 'COMMIT_EDITMSG');
  fs.writeFileSync(file, 'feat: close Epic 61\n');
  const refused = spawnSync('sh', [HOOK, file], { cwd: REPO, encoding: 'utf8', env: cleanEnv() });
  assert.strictEqual(refused.status, 1, refused.stdout + refused.stderr);
  fs.writeFileSync(file, 'feat(gate): give a moved AC a form\n');
  const clean = spawnSync('sh', [HOOK, file], { cwd: REPO, encoding: 'utf8', env: cleanEnv() });
  assert.strictEqual(clean.status, 0, clean.stdout + clean.stderr);
});

test('a commit-msg hook running the tool refuses the commit, and a reworded message goes through', () => {
  if (!hasSh) return;
  const root = makeRepo(BASE, 'ultracode/epic-61');
  const hooks = tmpDir('vnpi-hooks-');
  fs.writeFileSync(path.join(hooks, 'commit-msg'), `#!/bin/sh\nexec "${process.execPath}" "${TOOL}" --strict --message-file "$1"\n`, {
    mode: 0o755,
  });
  write(root, { 'skills/demo/new.md': 'clean\n' });
  git(root, ['add', '-A']);
  const commit = (message) =>
    spawnSync('git', ['-c', 'commit.gpgsign=false', '-c', `core.hooksPath=${hooks}`, 'commit', '-q', '-m', message], {
      cwd: root,
      env: cleanEnv(),
      encoding: 'utf8',
    });
  const before = git(root, ['rev-parse', 'HEAD']).trim();
  const refused = commit('feat: build story 61-1');
  assert.notStrictEqual(refused.status, 0, refused.stdout + refused.stderr);
  assert.strictEqual(git(root, ['rev-parse', 'HEAD']).trim(), before);
  const reworded = commit('feat(demo): add a clean page');
  assert.strictEqual(reworded.status, 0, reworded.stdout + reworded.stderr);
  assert.notStrictEqual(git(root, ['rev-parse', 'HEAD']).trim(), before);
});

// --- The tool against real repositories ---

test('a branch with clean messages and lines passes', () => {
  const root = makeRepo(BASE);
  write(root, { 'skills/demo/SKILL.md': '# Demo\n\nRead the AC-keyed table as UTF-8.\n' });
  commitAll(root, 'feat(demo): read the table as UTF-8 (#281)');
  const { status, out } = run(root);
  assert.strictEqual(status, 0, out);
  assert.match(out, /No planning ids: commit messages and lines added since main\./);
});

test('run locally on a branch named after an Epic, with clean messages, the tool exits 0', () => {
  const root = makeRepo(BASE, 'ultracode/epic-61');
  write(root, { 'skills/demo/new.md': 'clean\n' });
  commitAll(root, 'feat(demo): add a clean page');
  const { status, out } = run(root);
  assert.strictEqual(status, 0, out);
  assert.doesNotMatch(out, /epic-61/);
});

test('a commit message that carries an id fails, subject or body', () => {
  const root = makeRepo(BASE);
  write(root, { 'skills/demo/new.md': 'clean\n' });
  commitAll(root, 'feat: build story 61-1\n\nMeets FR-99.');
  const { status, out } = run(root);
  assert.strictEqual(status, 1, out);
  assert.match(out, /commit [0-9a-f]{8} "feat: build story 61-1" \(message line 1\): story 61-1/);
  assert.match(out, /\(message line 3\): FR-99/);
  assert.match(out, /2 planning id finding/);
});

test('a merge commit inside the branch is read like any other commit', () => {
  const root = makeRepo(BASE);
  git(root, ['switch', '-q', '-c', 'side']);
  write(root, { 'skills/demo/side.md': 'clean\n' });
  commitAll(root, 'feat(demo): add a side page');
  git(root, ['switch', '-q', 'feature']);
  write(root, { 'skills/demo/main.md': 'clean\n' });
  commitAll(root, 'feat(demo): add a main page');
  git(root, ['merge', '-q', '--no-ff', '-m', 'Merge the 61-1-sample-story work', 'side']);
  const { status, out } = run(root);
  assert.strictEqual(status, 1, out);
  assert.match(out, /"Merge the 61-1-sample-story work" \(message line 1\): 61-1-sample-story/);
});

test('an added line with a family id fails, and an untouched old one does not', () => {
  const root = makeRepo({ ...BASE, 'skills/demo/old.md': 'old FR-99 left alone\n' });
  write(root, { 'skills/demo/old.md': 'old FR-99 left alone\nnew line meets NFR-9\n' });
  commitAll(root, 'feat(demo): add a line');
  const { status, out } = run(root);
  assert.strictEqual(status, 1, out);
  assert.match(out, /skills\/demo\/old\.md:2: NFR-9: new line meets NFR-9/);
  assert.doesNotMatch(out, /old\.md:1:/);
});

test('added lines in fixtures folders, the own tests and CHANGELOG.md are not read', () => {
  const root = makeRepo(BASE);
  write(root, {
    'test/fixtures/plan/prd.md': '# Invented\n\nFR-99 and NFR-9\n',
    'skills/ultracode-goal/scripts/tests/fixtures/plan/epics.md': 'AD-9\n',
    'test/test-validate-no-planning-ids.js': '// FR-99\n',
    'CHANGELOG.md': '# Changelog\n\n- meets FR-99\n',
  });
  commitAll(root, 'test(demo): add invented fixtures');
  const { status, out } = run(root);
  assert.strictEqual(status, 0, out);
});

test('an added line with an id the module uses passes', () => {
  const root = makeRepo(BASE);
  write(root, { 'skills/demo/ids.md': 'UNIT-1, INT-1, BSD-3, AC-9 and UTF-8\n' });
  commitAll(root, 'docs(demo): list the test ids');
  const { status, out } = run(root);
  assert.strictEqual(status, 0, out);
});

test('an uncommitted working-tree line is checked too', () => {
  const root = makeRepo(BASE);
  write(root, { 'skills/demo/SKILL.md': '# Demo\nwip meets FR-99\n' });
  const { status, out } = run(root);
  assert.strictEqual(status, 1, out);
  assert.match(out, /skills\/demo\/SKILL\.md:2: FR-99/);
});

test('without --strict findings are reported and the exit code is 0', () => {
  const root = makeRepo(BASE);
  write(root, { 'skills/demo/SKILL.md': '# Demo\nmeets FR-99\n' });
  const { status, out } = run(root, ['--base', 'main']);
  assert.strictEqual(status, 0, out);
  assert.match(out, /1 planning id finding/);
});

test('a missing base skips the history checks locally and fails in CI', () => {
  const root = makeRepo(BASE);
  write(root, { 'skills/demo/SKILL.md': '# Demo\nmeets FR-99\n' });
  const local = run(root, ['--strict', '--base', 'origin/nope']);
  assert.strictEqual(local.status, 0, local.out);
  assert.match(local.out, /skipped: origin\/nope not found/);
  const ci = run(root, ['--strict', '--base', 'origin/nope'], { CI: 'true' });
  assert.strictEqual(ci.status, 2, ci.out);
  assert.match(ci.out, /base origin\/nope not found/);
});

test('on a push, EM_DASH_BASE set to the commit before the push checks the pushed commits', () => {
  const root = makeRepo(BASE);
  git(root, ['switch', '-q', 'main']);
  const before = git(root, ['rev-parse', 'HEAD']).trim();
  write(root, { 'skills/demo/new.md': 'clean\n' });
  commitAll(root, 'feat: close Epic 61');
  git(root, ['update-ref', 'refs/remotes/origin/main', 'main']);
  const self = run(root, ['--strict'], { CI: 'true' });
  assert.strictEqual(self.status, 0, self.out);
  const pushed = run(root, ['--strict'], { CI: 'true', EM_DASH_BASE: before });
  assert.strictEqual(pushed.status, 1, pushed.out);
  assert.match(pushed.out, /"feat: close Epic 61" \(message line 1\): Epic 61/);
});

// --- On a pull request ---

function pullRequestRepo() {
  const root = makeRepo(BASE, 'ultracode/epic-61');
  git(root, ['update-ref', 'refs/remotes/origin/main', 'main']);
  write(root, { 'skills/demo/new.md': 'clean\n' });
  commitAll(root, 'feat(demo): add a clean page');
  return root;
}

test('on a pull request, a head branch named after an Epic is refused', () => {
  const root = pullRequestRepo();
  const env = {
    ...pullRequestEnv({ title: 'feat(demo): add a clean page', body: null, head: { ref: 'ultracode/epic-61' } }, 'ultracode/epic-61'),
    GITHUB_BASE_REF: 'main',
  };
  const { status, out } = run(root, ['--strict'], env);
  assert.strictEqual(status, 1, out);
  assert.match(out, /pull request head branch name: epic-61: ultracode\/epic-61/);
  assert.match(out, /::error::Planning id epic-61 in the pull request head branch name: push the commits under a branch name/);
});

test('on a pull request, an id in the title or the body is refused, by line', () => {
  const root = pullRequestRepo();
  const env = {
    ...pullRequestEnv(
      { title: 'feat: build story 61-1', body: 'Why it matters.\r\n\r\nMeets FR-99.', head: { ref: 'feat/demo-page' } },
      'feat/demo-page',
    ),
    GITHUB_BASE_REF: 'main',
  };
  const { status, out } = run(root, ['--strict'], env);
  assert.strictEqual(status, 1, out);
  assert.match(out, /pull request title: story 61-1: feat: build story 61-1/);
  assert.match(out, /pull request body \(line 3\): FR-99: Meets FR-99\./);
  assert.match(out, /edit the title: the edit runs this check again/);
  assert.match(out, /2 planning id finding/);
});

test('on a pull request with a clean title, body and branch name, the tool passes', () => {
  const root = pullRequestRepo();
  const env = {
    ...pullRequestEnv(
      { title: 'feat(demo): add a clean page', body: 'Fixes #281.\n\nReads the AC-keyed table as UTF-8.', head: { ref: 'feat/demo-page' } },
      'feat/demo-page',
    ),
    GITHUB_BASE_REF: 'main',
  };
  const { status, out } = run(root, ['--strict'], env);
  assert.strictEqual(status, 0, out);
  assert.match(out, /and the pull request's title, body and head branch name\./);
});

test('the head branch name falls back to the payload when GITHUB_HEAD_REF is unset', () => {
  const root = pullRequestRepo();
  const env = {
    ...pullRequestEnv({ title: 'feat(demo): add a clean page', body: '', head: { ref: 'ultracode/epic-61' } }),
    GITHUB_BASE_REF: 'main',
  };
  const { status, out } = run(root, ['--strict'], env);
  assert.strictEqual(status, 1, out);
  assert.match(out, /pull request head branch name: epic-61/);
});

test('on a pull request, an unreadable payload exits 2', () => {
  const root = pullRequestRepo();
  const missing = run(root, ['--strict'], {
    GITHUB_ACTIONS: 'true',
    GITHUB_EVENT_NAME: 'pull_request',
    GITHUB_EVENT_PATH: path.join(root, 'nope.json'),
    GITHUB_BASE_REF: 'main',
  });
  assert.strictEqual(missing.status, 2, missing.out);
  assert.match(missing.out, /cannot read the event payload/);
  const empty = run(root, ['--strict'], { ...pullRequestEnv(undefined, 'feat/demo-page'), GITHUB_BASE_REF: 'main' });
  assert.strictEqual(empty.status, 2, empty.out);
  assert.match(empty.out, /no pull request title/);
});

test("the body of this repository's own release and Dependabot pull requests is not read, their title and branch are", () => {
  const root = pullRequestRepo();
  const own = (headRef, title, repo = 'owner/repo') => ({
    ...pullRequestEnv(
      { title, body: 'Rendered notes: story 61-1 and Epic 61.', head: { ref: headRef, repo: { full_name: repo } } },
      headRef,
    ),
    GITHUB_BASE_REF: 'main',
  });
  const withRepository = (env) => {
    const payload = JSON.parse(fs.readFileSync(env.GITHUB_EVENT_PATH, 'utf8'));
    fs.writeFileSync(env.GITHUB_EVENT_PATH, JSON.stringify({ ...payload, repository: { full_name: 'owner/repo' } }));
    return env;
  };
  const bot = run(root, ['--strict'], withRepository(own('release/bot/v9.9.9-1-1', 'release: bump to v9.9.9')));
  assert.strictEqual(bot.status, 0, bot.out);
  assert.match(bot.out, /title and head branch name \(its body is generated\)/);
  const deps = run(
    root,
    ['--strict'],
    withRepository(own('dependabot/github_actions/actions/checkout-9.9.9', 'chore(deps): bump actions/checkout')),
  );
  assert.strictEqual(deps.status, 0, deps.out);
  const badTitle = run(root, ['--strict'], withRepository(own('release/bot/v9.9.9-1-1', 'release: close Epic 61')));
  assert.strictEqual(badTitle.status, 1, badTitle.out);
  assert.match(badTitle.out, /pull request title: Epic 61/);
  const fork = run(root, ['--strict'], withRepository(own('release/bot/v9.9.9-1-1', 'release: bump to v9.9.9', 'someone/fork')));
  assert.strictEqual(fork.status, 1, fork.out);
  assert.match(fork.out, /pull request body \(line 1\)/);
});

test('validate:em-dash runs both checks with node alone, so the em-dash job can run it before npm ci', () => {
  assert.strictEqual(
    PACKAGE.scripts['validate:em-dash'],
    'node tools/run-checks.js --strict tools/validate-no-em-dash.js tools/validate-no-planning-ids.js',
  );
  assert.ok(QUALITY.indexOf('run: npm run validate:em-dash') < QUALITY.indexOf('run: npm ci', QUALITY.indexOf('em-dash:')));
  for (const tool of ['run-checks.js', 'validate-no-em-dash.js', 'validate-no-planning-ids.js']) {
    const source = fs.readFileSync(path.join(REPO, 'tools', tool), 'utf8');
    for (const [, name] of source.matchAll(/require\('([^']+)'\)/g)) {
      assert.ok(name.startsWith('node:') || name.startsWith('./'), `${tool} requires ${name}`);
    }
  }
});

test('tools/run-checks.js runs every tool after one fails and exits with the highest code', () => {
  const dir = tmpDir('vnpi-runner-');
  const tool = (name, code) => {
    const file = path.join(dir, name);
    fs.writeFileSync(
      file,
      `console.log('${name} ' + process.argv.slice(2).join(' ') + ' ' + process.env.EM_DASH_BASE); process.exitCode = ${code};\n`,
    );
    return file;
  };
  const runner = path.join(REPO, 'tools', 'run-checks.js');
  const result = spawnSync(process.execPath, [runner, '--strict', tool('first.js', 1), tool('second.js', 0), tool('third.js', 2)], {
    encoding: 'utf8',
    env: cleanEnv({ EM_DASH_BASE: 'base-ref' }),
  });
  assert.strictEqual(result.status, 2, result.stdout + result.stderr);
  assert.match(result.stdout, /first\.js --strict base-ref\nsecond\.js --strict base-ref\nthird\.js --strict base-ref/);
  const none = spawnSync(process.execPath, [runner, '--strict'], { encoding: 'utf8', env: cleanEnv() });
  assert.strictEqual(none.status, 2);
});

test('outside a pull request the head branch, the title and the body are not read', () => {
  const root = pullRequestRepo();
  // A push run: GitHub sets no GITHUB_HEAD_REF, and the payload holds no pull request.
  const push = run(root, ['--strict'], {
    ...pullRequestEnv({ title: 'feat: close Epic 61' }, 'ultracode/epic-61'),
    GITHUB_EVENT_NAME: 'push',
    GITHUB_BASE_REF: 'main',
  });
  assert.strictEqual(push.status, 0, push.out);
  // A local run with leftover variables: no GITHUB_ACTIONS, so nothing is read.
  const local = run(root, ['--strict', '--base', 'main'], { GITHUB_EVENT_NAME: 'pull_request', GITHUB_HEAD_REF: 'ultracode/epic-61' });
  assert.strictEqual(local.status, 0, local.out);
});

for (const root of tmpRoots) fs.rmSync(root, { recursive: true, force: true });

console.log(`\n${passed} passed, ${failed} failed`);
if (failed > 0) process.exit(1);
