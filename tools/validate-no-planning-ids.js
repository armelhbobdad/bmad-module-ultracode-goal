/**
 * Planning Id Validator
 *
 * The planning documents of this repository (its requirements, architecture,
 * Epics and stories) are private. An id taken from them and written into
 * public text points at something no reader can open, so this tool refuses
 * such ids in the text a branch adds.
 *
 * What it checks:
 * - Commit messages: the subject and body of every commit on the branch since
 *   its merge base with the base branch, merge commits included: a merge
 *   commit inside a branch stays in the history like any other commit.
 * - On a pull request only: the head branch's name (GITHUB_HEAD_REF) and the
 *   pull request's title and body, read from the event payload
 *   (GITHUB_EVENT_PATH). When a pull request merges, GitHub writes one more
 *   commit after every check has run: its subject carries the head branch's
 *   name and its body the pull request's title. No check on the branch can
 *   read that commit, so its parts are read here, and quality.yaml runs again
 *   when the title or the body is edited. The body is read as the pull
 *   request's own public text, except on this repository's own release/bot/*
 *   and dependabot/* branches, whose bodies are generated (the release notes,
 *   an upstream changelog). A local run never reads the current branch's
 *   name: a branch can be committed on under one name and pushed under
 *   another.
 * - In the subject GitHub gives a merge commit ("Merge pull request #<n> from
 *   <owner>/<branch>"), the owner's login is not read: it is no text written
 *   from this repository.
 * - Added lines: every line the branch adds to a tracked file, against the
 *   same merge base, under the narrower rule below. Lines already in the
 *   tree are never read.
 * - --message-file <path>: the one message the commit-msg hook hands over,
 *   without git's comment lines and without anything below the scissors line
 *   that `git commit --verbose` writes (cleanMessage says when comment lines
 *   are read). Nothing else is read.
 *
 * The rule for messages, titles, bodies and branch names refuses:
 * - an Epic number: "Epic" and a number ("Epic 61", "epic-61", "--epic=61");
 * - a story number: "story" and two numbers joined by a hyphen or a dot
 *   ("story 61-1", "Story 61.1"); "story" and one number ("spawning story 2",
 *   "--max-stories 1") is about a run, and passes;
 * - a story key: two numbers and a slug joined by hyphens, the story number
 *   with up to two letters ("61-1-sample-story", "61-1a-sample-story"),
 *   unless it continues a longer number, as the version in
 *   "post-release-2-3-0-tidy" does, or its first number has four digits, as a
 *   date's year has, or it sits in a character class such as [0-9a-f]; a
 *   two-part version before a word ("bmad-6-11-notes") and a range with a
 *   unit before a word ("1-5s-between") read as a key, so write a version
 *   with dots;
 * - an id of one to six capital letters, a hyphen and a number, except the
 *   public names ALLOWED and ALLOWED_AFTER list (UTF-8, PEP-723, SHA-256,
 *   ISO-8601, RFC, CVE, GHSA and CWE numbers, the TEST-NET ranges);
 * - an id of a FAMILIES prefix in capitals glued to its number ("fr99" in
 *   capitals), or in any case joined to it by a hyphen or an underscore
 *   ("fr-99", "fr_99"), as a branch or a test name writes it.
 * A typographic dash (an en dash, a non-breaking hyphen) joins the parts of
 * an id as a hyphen does.
 * It lets through the module's own words (an Epic, a story, an AC, an
 * AC-keyed table), issue and pull request numbers (#281) and release tags.
 *
 * The rule for added lines is narrower, because the tree already holds many
 * tokens of the capital shape that are fine (test ids, licence names, the
 * module's own criterion numbers, UTF-8): it refuses only a FAMILIES prefix in
 * capitals, a hyphen and a number. Not read: files under a tests fixtures
 * folder, whose content is invented; this tool's own tests; CHANGELOG.md.
 *
 * Base branch for the history checks: as tools/validate-no-em-dash.js
 * resolves it (--base <ref>, $EM_DASH_BASE, origin/$GITHUB_BASE_REF on a pull
 * request, origin/main). A CI run fails with exit 2 when the base cannot be
 * resolved or a pull request's event payload cannot be read, because a
 * skipped check would pass silently. A local run skips the history checks and
 * says so.
 *
 * Usage:
 *   node tools/validate-no-planning-ids.js                      # Report findings (exit 0)
 *   node tools/validate-no-planning-ids.js --strict             # Exit 1 on any finding
 *   node tools/validate-no-planning-ids.js --base <ref>         # Diff against <ref>
 *   node tools/validate-no-planning-ids.js --root <dir>         # Check another checkout (its tests use this)
 *   node tools/validate-no-planning-ids.js --strict --message-file <file>   # The commit-msg hook
 */

const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { makeGit, resolveBase } = require('./validate-no-em-dash.js');

// The id families of the private plans. In capitals they are refused on an
// added line too; in lower case only in messages, titles, bodies and names.
const FAMILIES = [
  'FR',
  'NFR',
  'AD',
  'OQ',
  'RR',
  'SM',
  'KC',
  'IC',
  'INV',
  'OT',
  'RG',
  'NG',
  'SL',
  'RV',
  'SW',
  'CM',
  'CG',
  'LIM',
  'MN',
  'FG',
  'BC',
];
// Public names of the capital shape: the letters before the hyphen, and the
// TEST-NET ranges of RFC 5737, which read as NET and a number.
const ALLOWED = new Set(['UTF', 'PEP', 'SHA', 'ISO', 'RFC', 'CVE', 'GHSA', 'CWE']);
const ALLOWED_AFTER = { NET: 'TEST-' };

// What may stand between "Epic" or "story" and its number: spaces and tabs,
// typographic spaces and dashes included (never a line break), a hyphen, an
// underscore, a hash, a quote, a backtick, an equals sign or a slash.
const SEP = String.raw`[ \t\u00a0\u2000-\u200b\u202f\u205f\u3000\u2010-\u2015\u2212_#'"\x60=/-]*`;
const FAMILY = FAMILIES.join('|');
// The dashes that may join the parts of an id: the hyphen, and the
// typographic dashes an editor or a paste brings in.
const DASH = String.raw`[-\u2010-\u2015\u2212]`;

const MESSAGE_RULES = [
  { re: new RegExp(String.raw`(?<![A-Za-z0-9])epics?${SEP}\d+`, 'gi') },
  { re: new RegExp(String.raw`(?<![A-Za-z0-9])stor(?:y|ies)${SEP}\d+(?:${DASH}|\.)\d+`, 'gi') },
  // Not inside a character class such as [0-9a-f] or [^0-9a-f].
  { re: /(?<!\d[-.]|[[^])\b\d{1,3}-\d{1,3}[a-z]{0,2}-[a-z][a-z0-9]*(?:-[a-z0-9]+)*/g },
  { re: new RegExp(String.raw`\b[A-Z]{1,6}${DASH}\d+`, 'g'), allowed: isAllowedName },
  { re: new RegExp(String.raw`(?<![A-Za-z0-9])(?:${FAMILY})\d+(?![A-Za-z0-9])`, 'g') },
  { re: new RegExp(String.raw`(?<![A-Za-z0-9])(?:${FAMILY})(?:${DASH}|_)\d+`, 'gi') },
];
// GitHub's subject for a merge commit: the owner's login is not read.
const MERGE_SUBJECT = /^(Merge pull request #\d+ from )[^/\s]+\//;
// Branches of this repository whose pull request body is generated.
const GENERATED_BODY_BRANCHES = ['release/bot/', 'dependabot/'];
const LINE_RULE = new RegExp(String.raw`\b(?:${FAMILY})-\d+`, 'g');

const OWN_TESTS = 'test/test-validate-no-planning-ids.js';
const FIXTURES = /(?:^|\/)tests?\/(?:[^/]+\/)*fixtures\//;
const HINT = "say what changed in the module's own terms: an id of the private planning documents points at nothing a reader can open";
const PR_EVENTS = new Set(['pull_request', 'pull_request_target']);
// The comment characters git may pick when core.commentChar is "auto".
const AUTO_COMMENT_CHARS = '#;@!$%^&|:';

/** True for a public name of the capital shape, such as UTF-8 or TEST-NET-1. */
function isAllowedName(token, text, index) {
  const letters = /^[A-Z]+/.exec(token)[0];
  const before = ALLOWED_AFTER[letters];
  return ALLOWED.has(letters) || (before !== undefined && text.slice(index - before.length, index) === before);
}

function argValue(argv, flag) {
  const index = argv.indexOf(flag);
  return index === -1 ? null : argv[index + 1];
}

/**
 * The planning ids one line of a message, a title, a body or a branch name
 * carries, in the order they appear, each once.
 *
 * @param {string} text - One line
 * @returns {string[]}
 */
function idsInText(text) {
  const found = [];
  for (const rule of MESSAGE_RULES) {
    for (const match of text.matchAll(rule.re)) {
      if (rule.allowed && rule.allowed(match[0], text, match.index)) continue;
      found.push({ index: match.index, token: match[0] });
    }
  }
  found.sort((a, b) => a.index - b.index || b.token.length - a.token.length);
  const tokens = [];
  let end = -1;
  for (const { index, token } of found) {
    if (index < end) continue; // inside a token already found
    tokens.push(token);
    end = index + token.length;
  }
  return tokens;
}

/**
 * Every line of a multi-line text that carries a planning id.
 *
 * @param {string} text
 * @returns {{line: number, text: string, tokens: string[]}[]}
 */
function findIdsInMessage(text) {
  const findings = [];
  for (const [index, line] of String(text).split(/\r?\n/).entries()) {
    const tokens = idsInText(index === 0 ? line.replace(MERGE_SUBJECT, '$1') : line);
    if (tokens.length > 0) findings.push({ line: index + 1, text: line, tokens });
  }
  return findings;
}

/** The ids of the private plans' families on one added line, each once. */
function idsInAddedLine(text) {
  return [...new Set(Array.from(text.matchAll(LINE_RULE), (match) => match[0]))];
}

/** True for a file whose added lines are not read. */
function isExempt(file) {
  return file === 'CHANGELOG.md' || file === OWN_TESTS || FIXTURES.test(file);
}

/**
 * The path a `+++ ` header names: git appends a tab to a name that holds a
 * space, and C-quotes a name that holds a tab, a quote, a backslash or a
 * control character even under core.quotePath=false. Null for an unreadable
 * quoted name.
 */
function headerPath(raw) {
  if (!raw.startsWith('"')) return raw.replace(/\t$/, '');
  const end = raw.lastIndexOf('"');
  if (end <= 0) return null;
  const escapes = { a: 7, b: 8, t: 9, n: 10, v: 11, f: 12, r: 13, '"': 34, '\\': 92 };
  const bytes = [];
  const body = raw.slice(1, end);
  for (let i = 0; i < body.length; i += 1) {
    if (body[i] !== '\\') {
      bytes.push(...Buffer.from(body[i], 'utf8'));
      continue;
    }
    const octal = /^[0-7]{3}/.exec(body.slice(i + 1));
    if (octal) {
      bytes.push(Number.parseInt(octal[0], 8));
      i += 3;
    } else if (body[i + 1] in escapes) {
      bytes.push(escapes[body[i + 1]]);
      i += 1;
    } else {
      return null;
    }
  }
  return Buffer.from(bytes).toString('utf8');
}

/**
 * Parse `git diff -U0` output into the added lines that carry a planning id.
 *
 * @param {string} diff - Output of git diff run with --src-prefix=a/ --dst-prefix=b/
 * @returns {{file: string, line: number, text: string, tokens: string[]}[]}
 */
function findAddedIds(diff) {
  const findings = [];
  let file = null;
  let lineNo = 0;
  // A `+++ ` line names the file only in a file's header, before its first
  // hunk: inside a hunk it is an added line whose text starts with "++ ".
  let inHunk = false;
  for (const raw of diff.split('\n')) {
    const line = raw.replace(/\r$/, '');
    if (line.startsWith('diff --git ')) {
      inHunk = false;
      file = null;
      continue;
    }
    if (!inHunk && line.startsWith('+++ ')) {
      const name = headerPath(line.slice(4));
      file = name !== null && name.startsWith('b/') ? name.slice(2) : null;
      continue;
    }
    if (line.startsWith('@@')) {
      inHunk = true;
      const match = /\+(\d+)/.exec(line);
      lineNo = match ? Number(match[1]) : 0;
      continue;
    }
    if (line.startsWith('+') && file) {
      const text = line.slice(1);
      if (!isExempt(file)) {
        const tokens = idsInAddedLine(text);
        if (tokens.length > 0) findings.push({ file, line: lineNo, text, tokens });
      }
      lineNo += 1;
    }
  }
  return findings;
}

/**
 * The comment prefixes git strips from a message it cleans up, from
 * core.commentString or core.commentChar ("#" when neither is set; every
 * character git may pick when either is "auto").
 */
function commentPrefixes(cwd) {
  for (const key of ['core.commentString', 'core.commentChar']) {
    let value = '';
    try {
      value = execFileSync('git', ['config', '--get', key], { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).replace(
        /\r?\n$/,
        '',
      );
    } catch {
      continue; // not set, or not in a repository
    }
    if (value === 'auto') return [...AUTO_COMMENT_CHARS];
    if (value) return [value];
  }
  return ['#'];
}

/**
 * The message as the commit will carry it once git cleans it up: nothing
 * from the scissors line on, and no comment line (the editor's template names
 * the current branch on one). With commit.cleanup set to verbatim, whitespace
 * or scissors, git keeps comment lines above the scissors line, so they are
 * read too.
 *
 * Under `git commit -m` or `-F`, or a --cleanup option on the command line,
 * git may keep a line that starts with the comment character, and this reads
 * it as a comment, because the hook cannot see the options: such a line is
 * left to the check on the pushed commits, which reads the commit as stored.
 */
function cleanMessage(text, prefixes, cleanup) {
  const lines = text.split(/\r?\n/);
  const kept = [];
  const keepsComments = ['verbatim', 'whitespace', 'scissors'].includes(cleanup);
  for (const line of lines) {
    if (prefixes.some((prefix) => line === `${prefix} ------------------------ >8 ------------------------`)) break;
    if (!keepsComments && prefixes.some((prefix) => line.startsWith(prefix))) {
      kept.push('');
      continue; // keeps the line numbers of the file
    }
    kept.push(line);
  }
  return kept.join('\n');
}

function gitConfig(cwd, key) {
  try {
    return execFileSync('git', ['config', '--get', key], { cwd, encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }).trim();
  } catch {
    return '';
  }
}

function checkMessageFile(file, strict) {
  let text;
  try {
    text = fs.readFileSync(file, 'utf8');
  } catch (error) {
    console.error(`error: cannot read the commit message file ${file}: ${error.message}`);
    return 2;
  }
  const cwd = process.cwd();
  const findings = findIdsInMessage(cleanMessage(text, commentPrefixes(cwd), gitConfig(cwd, 'commit.cleanup')));
  if (findings.length === 0) return 0;
  for (const finding of findings) {
    console.error(`commit message line ${finding.line}: ${finding.tokens.join(', ')}: ${finding.text.trim()}`);
  }
  console.error(
    `\nThe commit message carries ${findings.length === 1 ? 'a planning id' : 'planning ids'}: reword it and commit again (${HINT}).`,
  );
  return strict ? 1 : 0;
}

function checkCommitMessages(git, mergeBase) {
  // Merge commits too: one inside the branch stays in the history.
  const log = git(['log', '--format=%H%x1f%B%x1e', `${mergeBase}..HEAD`]);
  const findings = [];
  for (const record of log.split('\u001E')) {
    const [sha, body = ''] = record.replace(/^\s+/, '').split('\u001F');
    if (!sha) continue;
    const subject = body.split('\n')[0];
    for (const finding of findIdsInMessage(body)) findings.push({ commit: sha.slice(0, 8), subject, ...finding });
  }
  return findings;
}

function checkAddedLines(git, mergeBase) {
  const diff = git(['diff', '-U0', '--no-color', '--no-ext-diff', '--src-prefix=a/', '--dst-prefix=b/', mergeBase, '--', '.']);
  return findAddedIds(diff);
}

/**
 * On a pull request, the head branch's name and the title, which GitHub
 * writes into the merge commit, and the body, which is the pull request's
 * own public text. The body of a pull request from this repository's own
 * release/bot/* or dependabot/* branch is generated and not read. Null
 * outside a pull request.
 *
 * @returns {{headRef: string, title: string, body: string, bodySkipped: boolean}|{error: string}|null}
 */
function pullRequestText(env) {
  if (env.GITHUB_ACTIONS !== 'true' || !PR_EVENTS.has(env.GITHUB_EVENT_NAME)) return null;
  let payload;
  try {
    payload = JSON.parse(fs.readFileSync(env.GITHUB_EVENT_PATH, 'utf8'));
  } catch (error) {
    return { error: `cannot read the event payload (GITHUB_EVENT_PATH): ${error.message}` };
  }
  const pr = payload && payload.pull_request;
  if (!pr || typeof pr.title !== 'string') return { error: 'the event payload holds no pull request title' };
  const headRef = env.GITHUB_HEAD_REF || (pr.head && pr.head.ref) || '';
  if (!headRef) return { error: 'neither GITHUB_HEAD_REF nor the event payload names the head branch' };
  const headRepo = pr.head && pr.head.repo && pr.head.repo.full_name;
  const ownRepo = payload.repository && payload.repository.full_name;
  const generated = Boolean(headRepo && headRepo === ownRepo) && GENERATED_BODY_BRANCHES.some((prefix) => headRef.startsWith(prefix));
  const body = typeof pr.body === 'string' && !generated ? pr.body : '';
  return { headRef, title: pr.title, body, bodySkipped: generated };
}

function checkPullRequest(text) {
  const findings = [];
  for (const [part, value] of [
    ['head branch name', text.headRef],
    ['title', text.title],
    ['body', text.body],
  ]) {
    for (const finding of findIdsInMessage(value)) findings.push({ part, ...finding });
  }
  return findings;
}

function pullRequestHint(part) {
  if (part === 'head branch name') {
    return 'push the commits under a branch name that carries no planning id and open the pull request from it';
  }
  return `edit the ${part}: the edit runs this check again`;
}

function main(argv = process.argv.slice(2), env = process.env) {
  const strict = argv.includes('--strict');
  const messageFile = argValue(argv, '--message-file');
  if (messageFile) return checkMessageFile(messageFile, strict);

  const root = path.resolve(argValue(argv, '--root') || path.join(__dirname, '..'));
  const inCi = env.GITHUB_ACTIONS === 'true' || env.CI === 'true';
  const annotate = env.GITHUB_ACTIONS === 'true';
  const git = makeGit(root);

  const pr = pullRequestText(env);
  if (pr && pr.error) {
    console.error(`error: on a pull request, ${pr.error}, so its title, body and head branch name cannot be checked.`);
    return 2;
  }
  const base = resolveBase(git, argv, env);
  if (!base.mergeBase && inCi) {
    console.error(`error: base ${base.ref} not found, so added lines and commit messages cannot be checked.`);
    console.error('Fetch it (actions/checkout with fetch-depth: 0) or pass --base <ref>.');
    return 2;
  }
  const commits = base.mergeBase ? checkCommitMessages(git, base.mergeBase) : [];
  const added = base.mergeBase ? checkAddedLines(git, base.mergeBase) : [];
  const prFindings = pr ? checkPullRequest(pr) : [];

  for (const finding of commits) {
    console.log(`commit ${finding.commit} "${finding.subject}" (message line ${finding.line}): ${finding.tokens.join(', ')}`);
    if (annotate) {
      console.log(`::error::Planning id ${finding.tokens.join(', ')} in the message of commit ${finding.commit}: reword the commit`);
    }
  }
  for (const finding of added) {
    console.log(`${finding.file}:${finding.line}: ${finding.tokens.join(', ')}: ${finding.text.trim()}`);
    if (annotate) console.log(`::error file=${finding.file},line=${finding.line}::Planning id ${finding.tokens.join(', ')}: ${HINT}`);
  }
  for (const finding of prFindings) {
    const where = finding.part === 'body' ? `pull request body (line ${finding.line})` : `pull request ${finding.part}`;
    console.log(`${where}: ${finding.tokens.join(', ')}: ${finding.text.trim()}`);
    if (annotate) console.log(`::error::Planning id ${finding.tokens.join(', ')} in the ${where}: ${pullRequestHint(finding.part)}`);
  }

  const total = commits.length + added.length + prFindings.length;
  const history = base.mergeBase
    ? `commit messages and lines added since ${base.ref}`
    : `nothing in the history (commit messages and added lines skipped: ${base.ref} not found)`;
  const prParts = pr && pr.bodySkipped ? 'title and head branch name (its body is generated)' : 'title, body and head branch name';
  const scope = pr ? `${history}, and the pull request's ${prParts}` : history;
  if (total === 0) {
    console.log(`No planning ids: ${scope}.`);
    return 0;
  }
  console.log(`\n${total} planning id finding(s) in ${scope}: ${HINT}.`);
  return strict ? 1 : 0;
}

if (require.main === module) {
  process.exitCode = main();
}

module.exports = { idsInText, findIdsInMessage, idsInAddedLine, isExempt, findAddedIds, cleanMessage, main };
