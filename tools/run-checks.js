/**
 * Check Runner
 *
 * Runs each tool named on the command line with node, one after the other,
 * and exits with the highest exit code among them, so a check that fails
 * does not hide the findings of the next one. npm's && would stop at the
 * first failure, and run-s needs npm ci, which the em-dash job of
 * quality.yaml runs only after these checks. Every option before the first
 * tool (such as --strict) is passed to each tool; the environment is
 * inherited.
 *
 * Usage:
 *   node tools/run-checks.js --strict tools/validate-no-em-dash.js tools/validate-no-planning-ids.js
 */

const { spawnSync } = require('node:child_process');
const path = require('node:path');

function main(argv = process.argv.slice(2)) {
  const options = argv.filter((arg) => arg.startsWith('--'));
  const tools = argv.filter((arg) => !arg.startsWith('--'));
  if (tools.length === 0) {
    console.error('usage: node tools/run-checks.js [--option ...] <tool.js> [<tool.js> ...]');
    return 2;
  }
  let worst = 0;
  for (const tool of tools) {
    const result = spawnSync(process.execPath, [path.resolve(tool), ...options], { stdio: 'inherit' });
    const code = result.status === null ? 1 : result.status;
    worst = Math.max(worst, code);
  }
  return worst;
}

if (require.main === module) {
  process.exitCode = main();
}

module.exports = { main };
