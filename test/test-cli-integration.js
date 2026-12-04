/**
 * CLI Integration Tests - Install/Update/Uninstall Flows
 *
 * End-to-end tests using temp directories to verify:
 * - Fresh install creates all expected files
 * - Update preserves config.yaml and replaces UCG files
 * - Uninstall removes all tracked files
 * - IDE skill installation for each target
 * - Manifest accuracy
 * - Native Windows: install and update refuse there, the other commands work
 *
 * Usage: node test/test-cli-integration.js
 */

const path = require('node:path');
const os = require('node:os');
const fs = require('fs-extra');
const yaml = require('js-yaml');

// ANSI colors
const colors = {
  reset: '[0m',
  green: '[32m',
  red: '[31m',
  yellow: '[33m',
  cyan: '[36m',
  dim: '[2m',
};

let passed = 0;
let failed = 0;

function assert(condition, testName, errorMessage = '') {
  if (condition) {
    console.log(`${colors.green}✓${colors.reset} ${testName}`);
    passed++;
  } else {
    console.log(`${colors.red}✗${colors.reset} ${testName}`);
    if (errorMessage) {
      console.log(`  ${colors.dim}${errorMessage}${colors.reset}`);
    }
    failed++;
  }
}

/**
 * Create a temp directory for a test case.
 */
async function makeTempDir(label) {
  const dir = path.join(os.tmpdir(), `ucg-test-${label}-${Date.now()}`);
  await fs.ensureDir(dir);
  return dir;
}

/**
 * Suppress spinners, console.log, and stderr writes during install to keep test output clean.
 */
function suppressConsole() {
  const origLog = console.log;
  const origStdoutWrite = process.stdout.write;
  const origStderrWrite = process.stderr.write;
  console.log = () => {};
  process.stdout.write = () => true;
  process.stderr.write = () => true;
  return () => {
    console.log = origLog;
    process.stdout.write = origStdoutWrite;
    process.stderr.write = origStderrWrite;
  };
}

const STAGE_REFERENCES = ['ingest-and-scope.md', 'preflight.md', 'define-done.md', 'execute.md', 'gate.md', 'finalize.md'];

// ============================================================
// Test Suites
// ============================================================

async function testFreshInstall() {
  console.log(`${colors.yellow}Test Suite 1: Fresh Install${colors.reset}\n`);

  const projectDir = await makeTempDir('fresh');

  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const installer = new Installer();

    const config = {
      projectDir,
      ucgFolder: '_bmad/ucg',
      project_name: 'test-project',
      ides: ['claude-code'],
      install_learning: true,
      _action: 'fresh',
    };

    const restore = suppressConsole();
    const result = await installer.install(config);
    restore();

    assert(result.success === true, 'install returns success');

    // Verify UCG directory structure
    const ucgDir = path.join(projectDir, '_bmad/ucg');
    assert(await fs.pathExists(ucgDir), 'UCG directory created');

    const skillDir = path.join(ucgDir, 'ultracode-goal');
    assert(await fs.pathExists(path.join(skillDir, 'SKILL.md')), 'ultracode-goal/SKILL.md copied');
    assert(await fs.pathExists(path.join(skillDir, 'customize.toml')), 'customize.toml copied');

    // Verify all six stage references
    for (const ref of STAGE_REFERENCES) {
      assert(await fs.pathExists(path.join(skillDir, 'references', ref)), `references/${ref} copied`);
    }

    // Verify deterministic scripts and hooks
    assert(await fs.pathExists(path.join(skillDir, 'scripts', 'gate_eval.py')), 'scripts/gate_eval.py copied');
    assert(await fs.pathExists(path.join(skillDir, 'scripts', 'preflight_check.py')), 'scripts/preflight_check.py copied');
    assert(await fs.pathExists(path.join(skillDir, 'scripts', 'hooks', 'guard_pretooluse.py')), 'hooks/guard_pretooluse.py copied');
    assert(await fs.pathExists(path.join(skillDir, 'scripts', 'hooks', 'budget_stop.py')), 'hooks/budget_stop.py copied');

    // Verify dev artifacts are filtered out of the installed copy
    assert(!(await fs.pathExists(path.join(skillDir, 'scripts', 'tests'))), 'pytest suites not shipped');
    assert(!(await fs.pathExists(path.join(skillDir, '.analysis'))), '.analysis not shipped');
    assert(!(await fs.pathExists(path.join(skillDir, '.decision-log.md'))), '.decision-log.md not shipped');
    assert(!(await fs.pathExists(path.join(skillDir, 'scripts', '__pycache__'))), '__pycache__ not shipped');
    assert(!(await fs.pathExists(path.join(ucgDir, 'reports'))), 'skills/reports/ (builder reports) not shipped');

    // Verify module.yaml and VERSION
    assert(await fs.pathExists(path.join(ucgDir, 'module.yaml')), 'module.yaml copied');
    assert(await fs.pathExists(path.join(skillDir, 'assets', 'module.yaml')), 'standalone module.yaml travels inside the skill assets/');

    // Verify help-catalog registration (bmad-help routing)
    const catalogPath = path.join(projectDir, '_bmad/_config/bmad-help.csv');
    assert(await fs.pathExists(catalogPath), 'bmad-help.csv created');
    const catalogText = await fs.readFile(catalogPath, 'utf8');
    assert(catalogText.includes('UltraCode Goal,ultracode-goal,'), 'catalog has the ultracode-goal capability row');
    assert(catalogText.includes('UltraCode Goal,_meta,'), 'catalog has the module _meta row');
    assert(!(await fs.pathExists(path.join(projectDir, '_bmad/module-help.csv'))), 'module-help.csv not created when absent');
    const versionPath = path.join(ucgDir, 'VERSION');
    assert(await fs.pathExists(versionPath), 'VERSION file written');
    const versionContent = (await fs.readFile(versionPath, 'utf8')).trim();
    assert(/^\d+\.\d+\.\d+/.test(versionContent), 'VERSION contains a semver string');

    // Verify config.yaml
    const configPath = path.join(ucgDir, 'config.yaml');
    assert(await fs.pathExists(configPath), 'config.yaml created');
    const configContent = yaml.load(await fs.readFile(configPath, 'utf8'));
    assert(configContent.project_name === 'test-project', 'config.yaml has correct project_name');
    assert(configContent.output_folder === '_bmad-output', 'config.yaml has output_folder');
    assert(configContent.ucg_folder === '_bmad/ucg', 'config.yaml has ucg_folder');
    assert(Array.isArray(configContent.ides) && configContent.ides.includes('claude-code'), 'config.yaml has IDEs');

    // Verify the skill installed to the IDE directory (.claude/skills/)
    const claudeSkillsDir = path.join(projectDir, '.claude', 'skills');
    assert(await fs.pathExists(path.join(claudeSkillsDir, 'ultracode-goal', 'SKILL.md')), 'skill installed to .claude/skills/');
    assert(
      await fs.pathExists(path.join(claudeSkillsDir, 'ultracode-goal', 'scripts', 'gate_eval.py')),
      'skill scripts installed to .claude/skills/',
    );

    // Verify learning material
    assert(await fs.pathExists(path.join(projectDir, '_ucg-learn')), '_ucg-learn/ directory created');

    // Verify manifest
    const manifestPath = path.join(projectDir, '_bmad/_config/ucg-manifest.yaml');
    assert(await fs.pathExists(manifestPath), 'manifest created');
    const manifest = yaml.load(await fs.readFile(manifestPath, 'utf8'));
    assert(manifest.module === 'ucg', 'manifest has module: ucg');
    assert(manifest.action === 'fresh', 'manifest has action: fresh');
    assert(Array.isArray(manifest.files.ucg) && manifest.files.ucg.length > 0, 'manifest tracks UCG files');
    assert(Array.isArray(manifest.files.ide_skills) && manifest.files.ide_skills.length > 0, 'manifest tracks IDE skill files');
  } catch (error) {
    assert(false, 'fresh install completes without error', error.message);
  } finally {
    await fs.remove(projectDir);
  }

  console.log('');
}

async function testUpdatePreservesConfig() {
  console.log(`${colors.yellow}Test Suite 2: Update Preserves Config${colors.reset}\n`);

  const projectDir = await makeTempDir('update');

  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const installer = new Installer();

    // Step 1: Fresh install
    const config = {
      projectDir,
      ucgFolder: '_bmad/ucg',
      project_name: 'original-name',
      ides: ['claude-code'],
      install_learning: false,
      _action: 'fresh',
    };

    let restore = suppressConsole();
    await installer.install(config);
    restore();

    // Verify initial config
    const ucgDir = path.join(projectDir, '_bmad/ucg');
    const configPath = path.join(ucgDir, 'config.yaml');
    const origConfig = await fs.readFile(configPath, 'utf8');
    assert(origConfig.includes('original-name'), 'initial config has original project name');

    // Plant a stale sentinel inside the per-IDE skill copy. A genuine refresh
    // wipes and re-copies that directory (cleanUcgSkills removes it, then
    // installSkillsToIdes re-copies), so the sentinel must be GONE afterward.
    // If the update silently skips Step 5 (the stale-copy bug, which fired when
    // `ides` could not be recovered), the sentinel survives and the assertion below fails.
    const ideSkillDir = path.join(projectDir, '.claude', 'skills', 'ultracode-goal');
    const staleMarker = path.join(ideSkillDir, 'STALE.marker');
    await fs.writeFile(staleMarker, 'v0.3.0');

    // Step 2: Update (note: no `ides` in the update config — the installer must
    // force claude-code so the per-IDE copy is still refreshed)
    const updateConfig = {
      projectDir,
      ucgFolder: '_bmad/ucg',
      _action: 'update',
    };

    restore = suppressConsole();
    const result = await installer.install(updateConfig);
    restore();

    assert(result.success === true, 'update returns success');

    // Config should be preserved
    const updatedConfig = await fs.readFile(configPath, 'utf8');
    assert(updatedConfig.includes('original-name'), 'config.yaml preserved after update');

    // UCG files should still exist
    assert(await fs.pathExists(path.join(ucgDir, 'ultracode-goal', 'SKILL.md')), 'skill exists after update');
    assert(await fs.pathExists(path.join(ucgDir, 'module.yaml')), 'module.yaml exists after update');

    // The per-IDE copy must be genuinely refreshed: SKILL.md present AND the
    // planted stale sentinel wiped. pathExists(SKILL.md) alone is vacuous (the
    // update never touches .claude/skills, so SKILL.md survives regardless) — the
    // sentinel is what proves Step 5 actually re-copied the directory.
    assert(await fs.pathExists(path.join(ideSkillDir, 'SKILL.md')), 'Claude Code skill copy present after update');
    assert(!(await fs.pathExists(staleMarker)), 'stale sentinel wiped on update — per-IDE copy genuinely refreshed, not left stale');

    // Manifest should reflect update action
    const manifestPath = path.join(projectDir, '_bmad/_config/ucg-manifest.yaml');
    const manifest = yaml.load(await fs.readFile(manifestPath, 'utf8'));
    assert(manifest.action === 'update', 'manifest action is update');
  } catch (error) {
    assert(false, 'update flow completes without error', error.message);
  } finally {
    await fs.remove(projectDir);
  }

  console.log('');
}

async function testHelpCatalogRegistration() {
  console.log(`${colors.yellow}Test Suite 2b: Help Catalog Registration${colors.reset}\n`);

  const projectDir = await makeTempDir('help-catalog');

  // The assembled catalog header as the BMAD installer writes it
  const catalogHeader =
    'module,skill,display-name,menu-code,description,action,args,phase,preceded-by,followed-by,required,output-location,outputs';
  const foreignRow =
    'BMad Builder,bmad-module-builder,Validate Module,VM,"Check that a module\'s structure is complete.",validate-module,,anytime,,,false,bmad_builder_reports,validation report';

  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const { removeHelpEntries } = require('../tools/cli/lib/help-catalog');
    const installer = new Installer();

    // Seed a pre-existing BMad project: assembled catalog + module-help.csv
    const catalogPath = path.join(projectDir, '_bmad/_config/bmad-help.csv');
    await fs.ensureDir(path.dirname(catalogPath));
    await fs.writeFile(catalogPath, `${catalogHeader}\n${foreignRow}\n`, 'utf8');
    const moduleHelpPath = path.join(projectDir, '_bmad/module-help.csv');
    await fs.writeFile(moduleHelpPath, `${catalogHeader}\n${foreignRow}\n`, 'utf8');

    const config = {
      projectDir,
      ucgFolder: '_bmad/ucg',
      project_name: 'help-catalog-test',
      ides: [],
      install_learning: false,
      _action: 'fresh',
    };

    let restore = suppressConsole();
    await installer.install(config);
    restore();

    let catalogText = await fs.readFile(catalogPath, 'utf8');
    assert(catalogText.startsWith(catalogHeader), 'existing catalog header (preceded-by/followed-by) preserved');
    assert(catalogText.includes('BMad Builder,'), 'foreign module rows preserved');
    assert(catalogText.includes('UltraCode Goal,ultracode-goal,'), 'UCG capability row appended');

    const moduleHelpText = await fs.readFile(moduleHelpPath, 'utf8');
    assert(moduleHelpText.includes('UltraCode Goal,'), 'pre-existing module-help.csv also updated');
    assert(moduleHelpText.includes('BMad Builder,'), 'module-help.csv foreign rows preserved');

    // Re-install: anti-zombie keeps exactly one row set (no duplicates)
    restore = suppressConsole();
    await installer.install({ ...config, _action: 'update' });
    restore();

    catalogText = await fs.readFile(catalogPath, 'utf8');
    const ucgRowCount = catalogText.split('\n').filter((l) => l.startsWith('UltraCode Goal,')).length;
    // _meta + 4 capability rows (ultracode-goal + ucg-formalize + ucg-status + ucg-resolve); anti-zombie keeps the set stable across reinstall (not 10).
    assert(ucgRowCount === 5, 'reinstall is anti-zombie: _meta + 4 capability rows, no duplication', `found ${ucgRowCount}`);

    // Uninstall path: UCG rows removed, foreign rows survive
    const touched = await removeHelpEntries(projectDir, ['UltraCode Goal']);
    assert(touched.length === 2, 'uninstall touches both catalog targets', touched.join(', '));
    catalogText = await fs.readFile(catalogPath, 'utf8');
    assert(!catalogText.includes('UltraCode Goal,'), 'UCG rows removed from catalog on uninstall');
    assert(catalogText.includes('BMad Builder,'), 'foreign rows survive uninstall');

    // A catalog this module created alone (only UCG rows) is deleted outright
    const soloDir = await makeTempDir('help-catalog-solo');
    try {
      restore = suppressConsole();
      await installer.install({ ...config, projectDir: soloDir });
      restore();
      const soloCatalog = path.join(soloDir, '_bmad/_config/bmad-help.csv');
      assert(await fs.pathExists(soloCatalog), 'solo install creates the catalog');
      // A stray trailing blank line (hand-edited catalog) must not defeat deletion
      await fs.appendFile(soloCatalog, '\n', 'utf8');
      await removeHelpEntries(soloDir, ['UltraCode Goal']);
      assert(!(await fs.pathExists(soloCatalog)), 'header-only catalog deleted on uninstall (despite blank line)');
    } finally {
      await fs.remove(soloDir);
    }
  } catch (error) {
    assert(false, 'help catalog registration completes without error', error.message);
  } finally {
    await fs.remove(projectDir);
  }

  console.log('');
}

async function testUninstallCleansUp() {
  console.log(`${colors.yellow}Test Suite 3: Uninstall Cleanup${colors.reset}\n`);

  const projectDir = await makeTempDir('uninstall');

  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const { readManifest, MANIFEST_DIR, MANIFEST_FILE } = require('../tools/cli/lib/manifest');
    const installer = new Installer();

    // Install first
    const config = {
      projectDir,
      ucgFolder: '_bmad/ucg',
      project_name: 'uninstall-test',
      ides: ['claude-code'],
      install_learning: true,
      _action: 'fresh',
    };

    let restore = suppressConsole();
    await installer.install(config);
    restore();

    // Verify files exist before uninstall
    assert(await fs.pathExists(path.join(projectDir, '_bmad/ucg')), 'UCG dir exists before uninstall');
    assert(await fs.pathExists(path.join(projectDir, '_ucg-learn')), '_ucg-learn exists before uninstall');
    assert(await fs.pathExists(path.join(projectDir, '.claude/skills')), '.claude/skills exists before uninstall');

    // Read manifest
    const manifest = await readManifest(projectDir);
    assert(manifest !== null, 'manifest exists before uninstall');

    // Simulate uninstall: remove all tracked files (mirrors uninstall.js logic without interactive prompt)
    restore = suppressConsole();

    // Remove this module's help-catalog rows (mirrors uninstall.js)
    const { removeHelpEntries } = require('../tools/cli/lib/help-catalog');
    await removeHelpEntries(projectDir, manifest.help_catalog?.module_codes || []);

    // Remove IDE skill directories (directory-level cleanup, not file-by-file)
    for (const dir of manifest.directories || []) {
      const dirPath = path.join(projectDir, dir);
      if (await fs.pathExists(dirPath)) await fs.remove(dirPath);
      // Clean empty parent (e.g., .claude/ after removing .claude/skills)
      const parentDir = path.dirname(dirPath);
      if (await fs.pathExists(parentDir)) {
        const entries = await fs.readdir(parentDir);
        if (entries.length === 0) await fs.remove(parentDir);
      }
    }

    // Remove learning
    const learnDir = path.join(projectDir, '_ucg-learn');
    if (await fs.pathExists(learnDir)) await fs.remove(learnDir);

    // Remove UCG module
    const ucgDir = path.join(projectDir, manifest.ucg_folder);
    if (await fs.pathExists(ucgDir)) await fs.remove(ucgDir);

    // Remove manifest
    const manifestPath = path.join(projectDir, MANIFEST_DIR, MANIFEST_FILE);
    if (await fs.pathExists(manifestPath)) await fs.remove(manifestPath);
    const configDir = path.join(projectDir, MANIFEST_DIR);
    if (await fs.pathExists(configDir)) {
      const entries = await fs.readdir(configDir);
      if (entries.length === 0) await fs.remove(configDir);
    }
    const bmadDir = path.join(projectDir, '_bmad');
    if (await fs.pathExists(bmadDir)) {
      const entries = await fs.readdir(bmadDir);
      if (entries.length === 0) await fs.remove(bmadDir);
    }

    restore();

    // Verify everything is cleaned up
    assert(!(await fs.pathExists(path.join(projectDir, '_bmad/ucg'))), 'UCG dir removed');
    assert(!(await fs.pathExists(path.join(projectDir, '_ucg-learn'))), '_ucg-learn removed');
    assert(!(await fs.pathExists(path.join(projectDir, '.claude/skills'))), '.claude/skills removed');
    assert(!(await fs.pathExists(path.join(projectDir, '_bmad'))), '_bmad/ cleaned up (empty)');
  } catch (error) {
    assert(false, 'uninstall flow completes without error', error.message);
  } finally {
    await fs.remove(projectDir);
  }

  console.log('');
}

async function testIdeSkillInstallation() {
  console.log(`${colors.yellow}Test Suite 4: IDE Skill Installation${colors.reset}\n`);

  const projectDir = await makeTempDir('ide-skills');

  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const installer = new Installer();

    // UCG installs for Claude Code only.
    const testIdes = ['claude-code'];

    const config = {
      projectDir,
      ucgFolder: '_bmad/ucg',
      project_name: 'ide-test',
      ides: testIdes,
      install_learning: false,
      _action: 'fresh',
    };

    const restore = suppressConsole();
    await installer.install(config);
    restore();

    // Verify each IDE got the skill directory (not command files)
    const ideSkillDirs = {
      'claude-code': '.claude/skills',
    };

    for (const [ide, targetDir] of Object.entries(ideSkillDirs)) {
      const fullDir = path.join(projectDir, targetDir);
      const exists = await fs.pathExists(fullDir);
      assert(exists, `${ide}: ${targetDir}/ created`);

      if (exists) {
        const entries = await fs.readdir(fullDir);
        assert(entries.includes('ultracode-goal'), `${ide}: has the ultracode-goal skill directory`);

        const skillMd = path.join(fullDir, 'ultracode-goal', 'SKILL.md');
        assert(await fs.pathExists(skillMd), `${ide}: SKILL.md present`);

        // Verify the full skill travels: references + scripts + hooks
        for (const ref of STAGE_REFERENCES) {
          const refPath = path.join(fullDir, 'ultracode-goal', 'references', ref);
          if (!(await fs.pathExists(refPath))) {
            assert(false, `${ide}: references/${ref} present`);
          }
        }
        assert(true, `${ide}: all ${STAGE_REFERENCES.length} stage references present`);
        assert(await fs.pathExists(path.join(fullDir, 'ultracode-goal', 'scripts', 'hooks')), `${ide}: hooks travel with the skill`);
      }
    }

    // Verify SKILL.md content routing is intact
    const skillContent = await fs.readFile(path.join(projectDir, '.claude/skills/ultracode-goal/SKILL.md'), 'utf8');
    assert(skillContent.includes('## Stages'), 'SKILL.md has Stages routing table');
    assert(skillContent.includes('name: ultracode-goal'), 'SKILL.md frontmatter intact');
  } catch (error) {
    assert(false, 'IDE skill installation completes without error', error.message);
  } finally {
    await fs.remove(projectDir);
  }

  console.log('');
}

/**
 * Skill parity: `status` must be able to tell a stale copy from a current one.
 *
 * The presence checks it had before cannot. A run once opened with the loaded
 * copy one merge behind source, its formalize kernel missing a readiness guard
 * outright, and `status` reported every integrity row `present` throughout.
 *
 * Every case below mutates a REAL install and asserts the verdict flips, because
 * a parity check that only ever reports `ok` is the false green it replaces.
 */
async function testSkillParityDetection() {
  console.log(`${colors.yellow}Test Suite: Skill Parity Detection${colors.reset}\n`);

  const projectDir = await makeTempDir('parity');

  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const { getStatus } = require('../tools/cli/commands/status');
    const installer = new Installer();

    const restore = suppressConsole();
    await installer.install({
      projectDir,
      ucgFolder: '_bmad/ucg',
      project_name: 'parity-test',
      ides: ['claude-code'],
      install_learning: false,
      _action: 'fresh',
    });
    restore();

    const moduleSkill = path.join(projectDir, '_bmad/ucg/ultracode-goal');
    const ideSkill = path.join(projectDir, '.claude/skills/ultracode-goal');

    // (a) A fresh install is byte-clean on every copy.
    let status = await getStatus(projectDir);
    assert(status.skillParity?.module.ok === true, 'fresh install: module copy matches source');
    assert(status.skillParity.ides.length > 0, 'fresh install: at least one IDE copy compared');
    assert(
      status.skillParity.ides.every((entry) => entry.ok === true),
      'fresh install: every IDE copy matches source',
      JSON.stringify(status.skillParity.ides.map((e) => ({ ide: e.ide, missing: e.missing, drifted: e.drifted }))),
    );
    assert(status.versionMatch === true, 'fresh install: installed VERSION matches the CLI');

    // (b) Content drift is detected, and attributed to the copy that drifted.
    await fs.appendFile(path.join(moduleSkill, 'scripts/gate_eval.py'), '\n# drift\n');
    status = await getStatus(projectDir);
    assert(status.skillParity.module.ok === false, 'edited script: module copy reports drift');
    assert(
      status.skillParity.module.drifted.includes('scripts/gate_eval.py'),
      'edited script: names the drifted file',
      JSON.stringify(status.skillParity.module.drifted),
    );
    assert(
      status.skillParity.ides.every((entry) => entry.ok === true),
      'edited script: the IDE copy is unaffected (drift is per-copy, not smeared)',
    );

    // (c) A deleted reference is detected as missing, in the copy it was deleted from.
    await fs.remove(path.join(ideSkill, 'references/gate.md'));
    status = await getStatus(projectDir);
    const ide = status.skillParity.ides.find((entry) => entry.ide === 'claude-code');
    assert(ide.ok === false, 'deleted reference: IDE copy reports not-ok');
    assert(ide.missing.includes('references/gate.md'), 'deleted reference: names the missing file', JSON.stringify(ide.missing));

    // (d) FALSE-POSITIVE GUARD. Runtime bytecode inside an installed copy must
    // never read as drift, or the check cries wolf on any machine that ran the
    // suite and gets ignored.
    await fs.ensureDir(path.join(moduleSkill, 'scripts/__pycache__'));
    await fs.writeFile(path.join(moduleSkill, 'scripts/__pycache__/gate_eval.cpython-312.pyc'), 'x');
    status = await getStatus(projectDir);
    assert(
      !status.skillParity.module.extra.some((rel) => rel.includes('__pycache__')),
      'bytecode in an installed copy is not reported as drift',
      JSON.stringify(status.skillParity.module.extra),
    );

    // (e) A stale CONTENT file (deleted from source, still installed) fails,
    // because it stays loadable and inflates the raw reference count.
    await fs.writeFile(path.join(moduleSkill, 'references/retired-stage.md'), '# gone from source\n');
    status = await getStatus(projectDir);
    assert(
      status.skillParity.module.extraContent.includes('references/retired-stage.md'),
      'stale reference file is reported as extra content',
    );
    assert(status.skillParity.module.ok === false, 'stale reference file fails parity');

    // (f) A non-content extra is reported but does NOT fail, so a stray runtime
    // write cannot brick the signal.
    await fs.remove(path.join(moduleSkill, 'references/retired-stage.md'));
    await fs.writeFile(path.join(moduleSkill, 'scratch.txt'), 'runtime residue\n');
    status = await getStatus(projectDir);
    assert(status.skillParity.module.extra.includes('scratch.txt'), 'non-content extra is reported');
    assert(!status.skillParity.module.extraContent.includes('scratch.txt'), 'non-content extra is not counted as failing content');

    // (g) Version parity is an INDEPENDENT signal from content parity.
    await fs.writeFile(path.join(projectDir, '_bmad/ucg/VERSION'), '0.0.1');
    status = await getStatus(projectDir);
    assert(status.versionMatch === false, 'a behind VERSION file flips versionMatch');

    // (h) An absent copy is "not installed", never a silent pass.
    await fs.remove(ideSkill);
    status = await getStatus(projectDir);
    const gone = status.skillParity.ides.find((entry) => entry.ide === 'claude-code');
    assert(gone.present === false, 'absent IDE copy reports present: false');
    assert(gone.ok === null, 'absent IDE copy reports ok: null, never true');

    // (i) NEVER A FALSE GREEN. The walk records I/O failures instead of absorbing
    // them, and an incomplete walk yields ok:null (unverifiable) rather than a
    // verdict it cannot support.
    //
    // Every assertion here is `ok !== true`, deliberately, because that is the
    // only property that holds on BOTH platforms. `chmod` is a no-op on Windows,
    // so an "unreadable" tree is read fine there and the same staleness surfaces
    // as ok:false, while POSIX reports ok:null. Asserting the exact value would
    // pin a platform, not the guarantee.
    //
    // The tampered file sits under assets/, NOT references/ or scripts/. That is
    // the case an earlier probe of mine missed: only content paths make `extra`
    // fail, so a tampered non-content file inside an unreadable source subtree
    // used to come back a clean ok:true.
    const { compareTrees } = require('../tools/cli/lib/skill-parity');
    const fcSrc = path.join(projectDir, 'fc-src');
    const fcInst = path.join(projectDir, 'fc-inst');
    await fs.ensureDir(path.join(fcSrc, 'assets'));
    await fs.ensureDir(path.join(fcSrc, 'references'));
    await fs.writeFile(path.join(fcSrc, 'assets/module.yaml'), 'name: x\n');
    await fs.writeFile(path.join(fcSrc, 'references/a.md'), 'A\n');
    await fs.copy(fcSrc, fcInst);
    assert((await compareTrees(fcSrc, fcInst, 'module')).ok === true, 'unverifiable probe: identical trees are ok');

    await fs.writeFile(path.join(fcInst, 'assets/module.yaml'), 'name: TAMPERED\n');
    assert((await compareTrees(fcSrc, fcInst, 'module')).ok === false, 'unverifiable probe: a tampered non-content file is not ok');

    for (const locked of [path.join(fcSrc, 'assets'), path.join(fcInst, 'assets')]) {
      await fs.chmod(locked, 0o000);
      let verdict;
      try {
        verdict = await compareTrees(fcSrc, fcInst, 'module');
      } finally {
        await fs.chmod(locked, 0o755);
      }
      assert(verdict.ok !== true, `unreadable dir never reads as a clean install (${path.basename(path.dirname(locked))})`);
    }

    // A single unreadable FILE must not abort the command. It used to throw out
    // of compareTrees, past the caller, and kill every other status row with it.
    const lockedFile = path.join(fcInst, 'references/a.md');
    await fs.chmod(lockedFile, 0o000);
    let fileVerdict = null;
    let threw = false;
    try {
      fileVerdict = await compareTrees(fcSrc, fcInst, 'module');
    } catch {
      threw = true;
    } finally {
      await fs.chmod(lockedFile, 0o644);
    }
    assert(!threw, 'an unreadable file does not throw out of compareTrees');
    assert(fileVerdict && fileVerdict.ok !== true, 'an unreadable file never reads as a clean install');

    // An absent SOURCE tree must not read as a clean install either.
    assert(
      (await compareTrees(path.join(projectDir, 'no-such-source'), fcInst, 'module')).ok !== true,
      'absent source tree never reads as a clean install',
    );

    // And getStatus itself must survive a permission-damaged install rather than
    // trading every other row for one unreadable byte.
    const damaged = path.join(moduleSkill, 'scripts/gate_eval.py');
    await fs.chmod(damaged, 0o000);
    let survived = null;
    try {
      survived = await getStatus(projectDir);
    } catch {
      survived = null;
    } finally {
      await fs.chmod(damaged, 0o644);
    }
    assert(survived !== null, 'getStatus survives an unreadable file in the install');
    assert(survived && survived.installedVersion !== undefined, 'getStatus still reports the other rows');
  } finally {
    await fs.remove(projectDir);
  }

  console.log('');
}

/**
 * `status` covers every skill UCG installs, not only `ultracode-goal`.
 *
 * Preflight refuses to launch without `ucg-create-story` or `ucg-dev-story`, so
 * a `status` that checked one skill printed `matches source` on a project whose
 * every run stops at preflight. Each case removes part of a real install and
 * asserts both the data and the rendered row.
 */
async function testStatusCoversEverySkill() {
  console.log(`${colors.yellow}Test Suite: Status Covers Every UCG Skill${colors.reset}\n`);

  const projectDir = await makeTempDir('status-skills');
  // eslint-disable-next-line no-control-regex -- stripping ANSI escape codes from the rendered rows
  const strip = (text) => text.replaceAll(/\u001B\[\d+(?:;\d+)*m/g, '');

  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const { getStatus, displayStatus } = require('../tools/cli/commands/status');
    const { UCG_SKILLS } = require('../tools/cli/lib/ide-skills');
    const render = (status) => {
      const lines = [];
      const original = console.log;
      console.log = (...args) => lines.push(strip(args.join(' ')));
      try {
        displayStatus(status, '0.0.0-test');
      } finally {
        console.log = original;
      }
      return lines;
    };
    const row = (lines, label) => lines.find((line) => line.trimStart().startsWith(`${label}:`)) || '';

    const restore = suppressConsole();
    await new Installer().install({
      projectDir,
      ucgFolder: '_bmad/ucg',
      project_name: 'status-skills-test',
      ides: ['claude-code'],
      install_learning: false,
      _action: 'fresh',
    });
    restore();

    // (a) Every UCG skill is reported, in the module copy and the IDE copy.
    let status = await getStatus(projectDir);
    const names = (status.skills || []).map((skill) => skill.name);
    assert(
      JSON.stringify(names) === JSON.stringify([...UCG_SKILLS]),
      'status reports every skill in UCG_SKILLS',
      `got ${JSON.stringify(names)}`,
    );
    assert(
      (status.skills || []).every((skill) => skill.module.installed === true && skill.module.ok === true),
      'fresh install: every module copy is installed and matches source',
    );
    assert(
      (status.skills || []).every(
        (skill) => skill.ides.length > 0 && skill.ides.every((entry) => entry.installed === true && entry.ok === true),
      ),
      'fresh install: every IDE copy is installed and matches source',
    );
    let lines = render(status);
    assert(/installed/.test(row(lines, 'Skills')), 'fresh install: the Skills row says installed', row(lines, 'Skills'));
    assert(
      /matches source/.test(row(lines, 'module copy')),
      'fresh install: the module copy row matches source',
      row(lines, 'module copy'),
    );
    assert(
      /matches source/.test(row(lines, 'claude-code')),
      'fresh install: the claude-code row matches source',
      row(lines, 'claude-code'),
    );
    assert(!lines.some((line) => /out of sync|Refresh with/.test(line)), 'fresh install: no out-of-sync row and no refresh hint');

    // (b) A story skill lost from the IDE copy: preflight's story_skills blocker.
    await fs.remove(path.join(projectDir, '.claude/skills/ucg-dev-story'));
    status = await getStatus(projectDir);
    const devStory = (status.skills || []).find((skill) => skill.name === 'ucg-dev-story');
    const devIde = devStory && devStory.ides.find((entry) => entry.ide === 'claude-code');
    assert(devIde && devIde.present === false && devIde.installed === false, 'removed IDE story skill: reported not installed');
    assert(devStory && devStory.module.ok === true, 'removed IDE story skill: the module copy still matches');
    lines = render(status);
    assert(
      /out of sync/.test(row(lines, 'claude-code')) && !/matches source/.test(row(lines, 'claude-code')),
      'removed IDE story skill: the claude-code row is out of sync, not matches source',
      row(lines, 'claude-code'),
    );
    assert(
      lines.some((line) => /^\s+ucg-dev-story: not installed/.test(line)),
      'removed IDE story skill: a row names ucg-dev-story as not installed',
      lines.join('\n'),
    );
    assert(/matches source/.test(row(lines, 'module copy')), 'removed IDE story skill: the module copy row still matches source');
    // The hint is read from `status` started through the launcher as if Node ran
    // on Linux, so the case holds on any platform: on native Windows `status`
    // names the refusal's ways out in its place, which testNativeWindowsHints covers.
    const onLinux = await startCliAs('linux', ['status'], projectDir);
    assert(
      onLinux.status === 0 && oneLine(onLinux.stdout).includes('Refresh with: npx bmad-module-ultracode-goal update'),
      'removed IDE story skill: the refresh hint is shown',
      `exit ${onLinux.status}: ${oneLine(`${onLinux.stdout} ${onLinux.stderr}`).slice(0, 400)}`,
    );

    // (c) A module copy without its SKILL.md is not installed, and the Skills row says which.
    await fs.remove(path.join(projectDir, '_bmad/ucg/ucg-create-story/SKILL.md'));
    status = await getStatus(projectDir);
    const createStory = (status.skills || []).find((skill) => skill.name === 'ucg-create-story');
    assert(
      createStory && createStory.module.installed === false && createStory.module.ok === false,
      'module story skill without SKILL.md: not installed and not ok',
    );
    lines = render(status);
    assert(
      /5 of 6 installed/.test(row(lines, 'Skills')) && /ucg-create-story/.test(row(lines, 'Skills')),
      'module story skill without SKILL.md: the Skills row counts and names it',
      row(lines, 'Skills'),
    );
    assert(/out of sync/.test(row(lines, 'module copy')), 'module story skill without SKILL.md: the module copy row is out of sync');

    // (d) The ultracode-goal rows keep their shape for older readers.
    assert(status.skillInstalled === true, 'skillInstalled still reports the ultracode-goal module copy');
    assert(status.skillParity && status.skillParity.module.ok === true, 'skillParity still reports ultracode-goal');
  } catch (error) {
    assert(false, 'status covers every UCG skill without error', error.stack);
  } finally {
    await fs.remove(projectDir);
  }

  console.log('');
}

async function testManifestAccuracy() {
  console.log(`${colors.yellow}Test Suite 5: Manifest Accuracy${colors.reset}\n`);

  const projectDir = await makeTempDir('manifest');

  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const { readManifest } = require('../tools/cli/lib/manifest');
    const installer = new Installer();

    const config = {
      projectDir,
      ucgFolder: '_bmad/ucg',
      project_name: 'manifest-test',
      ides: ['claude-code'],
      install_learning: true,
      _action: 'fresh',
    };

    const restore = suppressConsole();
    await installer.install(config);
    restore();

    const manifest = await readManifest(projectDir);
    assert(manifest !== null, 'manifest readable');

    // Verify every file in manifest actually exists on disk
    let allExist = true;
    let missingFiles = [];
    const allFiles = [...manifest.files.ucg, ...manifest.files.ide_skills, ...manifest.files.learning];

    for (const file of allFiles) {
      if (!(await fs.pathExists(path.join(projectDir, file)))) {
        allExist = false;
        missingFiles.push(file);
      }
    }
    assert(allExist, `all ${allFiles.length} manifest files exist on disk`, missingFiles.join(', '));

    // Verify manifest metadata
    assert(manifest.ucg_folder === '_bmad/ucg', 'manifest has correct ucg_folder');
    assert(typeof manifest.version === 'string' && manifest.version.length > 0, 'manifest has version');
    assert(typeof manifest.installed_at === 'string', 'manifest has installed_at timestamp');

    // Verify directories list
    assert(Array.isArray(manifest.directories), 'manifest has directories array');
    assert(manifest.directories.includes('_bmad/ucg'), 'directories includes UCG folder');
    assert(manifest.directories.includes('_ucg-learn'), 'directories includes learning material');

    // Verify help-catalog registration record
    assert(manifest.help_catalog !== null && typeof manifest.help_catalog === 'object', 'manifest records help_catalog');
    assert(
      Array.isArray(manifest.help_catalog.module_codes) && manifest.help_catalog.module_codes.includes('UltraCode Goal'),
      'help_catalog records the module code',
    );
    assert(
      Array.isArray(manifest.help_catalog.targets) && manifest.help_catalog.targets.length > 0,
      'help_catalog records the touched targets',
    );
  } catch (error) {
    assert(false, 'manifest accuracy test completes without error', error.message);
  } finally {
    await fs.remove(projectDir);
  }

  console.log('');
}

async function testFreshInstallWithoutLearning() {
  console.log(`${colors.yellow}Test Suite 6: Install Without Learning Material${colors.reset}\n`);

  const projectDir = await makeTempDir('no-learn');

  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const installer = new Installer();

    const config = {
      projectDir,
      ucgFolder: '_bmad/ucg',
      project_name: 'no-learn-test',
      ides: [],
      install_learning: false,
      _action: 'fresh',
    };

    const restore = suppressConsole();
    await installer.install(config);
    restore();

    assert(!(await fs.pathExists(path.join(projectDir, '_ucg-learn'))), 'no _ucg-learn when learning disabled');

    // Manifest should have empty learning files list
    const { readManifest } = require('../tools/cli/lib/manifest');
    const manifest = await readManifest(projectDir);
    assert(manifest.files.learning.length === 0, 'manifest has no learning files');
    assert(manifest.files.ide_skills.length === 0, 'manifest has no IDE skill files (no IDEs selected)');
  } catch (error) {
    assert(false, 'install without learning completes without error', error.message);
  } finally {
    await fs.remove(projectDir);
  }

  console.log('');
}

async function testGitignoreEntries() {
  console.log(`${colors.yellow}Test Suite 7: .gitignore Entries${colors.reset}\n`);

  const ENTRY = '.claude/settings.local.json';

  const baseConfig = {
    project_name: 'gi-test',
    ucgFolder: '_bmad/ucg',
    ides: [],
    install_learning: false,
    _action: 'fresh',
  };

  // Case A: No .gitignore — creates one
  const dirA = await makeTempDir('gitignore-new');
  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const installer = new Installer();
    const restore = suppressConsole();
    await installer.install({ ...baseConfig, projectDir: dirA });
    restore();

    const giPath = path.join(dirA, '.gitignore');
    assert(await fs.pathExists(giPath), 'creates .gitignore when none exists');
    const content = await fs.readFile(giPath, 'utf8');
    assert(content.includes(ENTRY), `.gitignore contains ${ENTRY}`);
  } catch (error) {
    assert(false, 'gitignore creation test', error.message);
  } finally {
    await fs.remove(dirA);
  }

  // Case B: Existing .gitignore without entry — appends
  const dirB = await makeTempDir('gitignore-append');
  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const installer = new Installer();
    await fs.writeFile(path.join(dirB, '.gitignore'), 'node_modules/\n.env\n', 'utf8');
    const restore = suppressConsole();
    await installer.install({ ...baseConfig, projectDir: dirB });
    restore();

    const content = await fs.readFile(path.join(dirB, '.gitignore'), 'utf8');
    assert(content.includes('node_modules/'), 'preserves existing entries');
    assert(content.includes(ENTRY), `appends ${ENTRY} entry`);
    const occurrences = content.split(ENTRY).length - 1;
    assert(occurrences === 1, 'entry appears exactly once');
  } catch (error) {
    assert(false, 'gitignore append test', error.message);
  } finally {
    await fs.remove(dirB);
  }

  // Case C: .gitignore already has entry — no duplicate
  const dirC = await makeTempDir('gitignore-dup');
  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const installer = new Installer();
    await fs.writeFile(path.join(dirC, '.gitignore'), `node_modules/\n${ENTRY}\n`, 'utf8');
    const restore = suppressConsole();
    await installer.install({ ...baseConfig, projectDir: dirC });
    restore();

    const content = await fs.readFile(path.join(dirC, '.gitignore'), 'utf8');
    const occurrences = content.split(ENTRY).length - 1;
    assert(occurrences === 1, 'does not duplicate existing entry');
  } catch (error) {
    assert(false, 'gitignore no-duplicate test', error.message);
  } finally {
    await fs.remove(dirC);
  }

  // Case D: .gitignore without trailing newline — appends cleanly
  const dirD = await makeTempDir('gitignore-nonl');
  try {
    const { Installer } = require('../tools/cli/lib/installer');
    const installer = new Installer();
    await fs.writeFile(path.join(dirD, '.gitignore'), 'node_modules/', 'utf8');
    const restore = suppressConsole();
    await installer.install({ ...baseConfig, projectDir: dirD });
    restore();

    const content = await fs.readFile(path.join(dirD, '.gitignore'), 'utf8');
    assert(!content.includes(`node_modules/${ENTRY}`), 'entry on its own line (not appended to previous)');
    assert(content.includes(ENTRY), 'entry present after no-newline file');
  } catch (error) {
    assert(false, 'gitignore no-trailing-newline test', error.message);
  } finally {
    await fs.remove(dirD);
  }

  console.log('');
}

// ============================================================
// Test Suite 8: Step 6b — UCG-awareness shaping
// ============================================================

const REPO_ROOT = path.resolve(__dirname, '..');
// Vendored under skills/.../tests/fixtures/ so the suite stays hermetic in CI
// (the real _bmad/ tree is gitignored and absent on a clean checkout). BMAD
// before 6.11 ships a single-file engine that defines deep_merge; 6.11 moved
// the merge into config_utils.py as structural_merge.
const ENGINE_FIXTURES = path.join(REPO_ROOT, 'skills', 'ultracode-goal', 'scripts', 'tests', 'fixtures');
const ENGINE_BEFORE_6_11 = path.join(ENGINE_FIXTURES, 'engine');
const ENGINE_6_12 = path.join(ENGINE_FIXTURES, 'engine-6.12');

/**
 * Copy a real BMAD engine's scripts into a temp project's _bmad/scripts/ so
 * merge_customization.py resolves them exactly as it will at install time
 * (mirrors ENGINES in skills/.../tests/test_merge_customization.py).
 */
async function seedEngine(projectDir, engineDir = ENGINE_BEFORE_6_11) {
  const destDir = path.join(projectDir, '_bmad', 'scripts');
  await fs.ensureDir(destDir);
  for (const name of await fs.readdir(engineDir)) {
    if (name.endsWith('.py')) await fs.copy(path.join(engineDir, name), path.join(destDir, name));
  }
}

/** Seed present BMAD skills by creating .claude/skills/{skill}/ dirs. */
async function seedSkills(projectDir, skills) {
  for (const skill of skills) {
    await fs.ensureDir(path.join(projectDir, '.claude', 'skills', skill));
  }
}

/**
 * Spy on clack's log.warn AND note/outro so emitted warning + note strings are
 * captured into one joined string BEFORE suppressConsole() reassigns stdout
 * (suppressConsole swallows stdout, so reading stdout won't work). Returns
 * {joined(), restore()}.
 */
function spyClackSinks() {
  const clack = require('@clack/prompts');
  const captured = [];
  const origWarn = clack.log.warn;
  const origInfo = clack.log.info;
  const origNote = clack.note;
  const origOutro = clack.outro;
  clack.log.warn = (msg) => captured.push(String(msg));
  clack.log.info = (msg) => captured.push(String(msg));
  clack.note = (body, title) => captured.push(String(body) + '\n' + String(title));
  clack.outro = (msg) => captured.push(String(msg));
  return {
    captured,
    joined: () => captured.join('\n'),
    restore: () => {
      clack.log.warn = origWarn;
      clack.log.info = origInfo;
      clack.note = origNote;
      clack.outro = origOutro;
    },
  };
}

const PLANNING_SKILLS = ['bmad-prd', 'bmad-architecture', 'bmad-create-epics-and-stories', 'ucg-create-story'];

async function testStep6bUcgAwareness() {
  console.log(`${colors.yellow}Test Suite 8: Step 6b — UCG-awareness shaping${colors.reset}\n`);

  const { Installer } = require('../tools/cli/lib/installer');
  const { promptInstall } = require('../tools/cli/lib/ui');

  // --- ui.js promptInstall surfaces exactly one new opt-in -------------
  // (a) the confirm wiring: grep-style assertions on the source.
  {
    const uiSrc = await fs.readFile(path.join(REPO_ROOT, 'tools/cli/lib/ui.js'), 'utf8');
    const enableCount = (uiSrc.match(/enable_ucg_awareness/g) || []).length;
    assert(enableCount >= 1, 'ui.js references enable_ucg_awareness', `count=${enableCount}`);
    // the new confirm carries initialValue: false (off-by-default twin)
    assert(/initialValue:\s*false/.test(uiSrc), 'a confirm with initialValue: false exists (off-by-default)');
    // it is threaded onto the returned config object
    assert(/return\s*{[\s\S]*enable_ucg_awareness[\s\S]*}/.test(uiSrc), 'enable_ucg_awareness threaded onto returned config');
  }

  // (b) opt-out is a true no-op: install({enable_ucg_awareness:false}) writes
  //     no _bmad/custom/*.toml even with engine + skills present. Anti-vacuous
  //     twin: deleting the gate (always-write) would create the file here.
  {
    const projectDir = await makeTempDir('s6b-optout');
    try {
      await seedEngine(projectDir);
      await seedSkills(projectDir, PLANNING_SKILLS);
      const installer = new Installer();
      const restore = suppressConsole();
      const result = await installer.install({
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'optout',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: false,
        _action: 'fresh',
      });
      restore();
      assert(result.success === true, 'opt-out install returns success');
      const customDir = path.join(projectDir, '_bmad', 'custom');
      const wrote = (await fs.pathExists(customDir)) ? await fs.readdir(customDir) : [];
      const tomls = wrote.filter((f) => f.endsWith('.toml'));
      assert(tomls.length === 0, 'Twin: opt-out writes NO _bmad/custom/*.toml', `found ${tomls.join(', ')}`);
    } catch (error) {
      assert(false, 'opt-out no-op completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  // (c) promptInstall returns the boolean from the confirm mock, and the
  //     update path leaves it falsy. ui.js DESTRUCTURES @clack/prompts at load;
  //     clack's exports are non-configurable bindings (reassignment is a silent
  //     no-op), so we replace the CACHED clack module exports with a writable
  //     copy BEFORE re-requiring ui.js, and run in a fresh temp cwd so the
  //     existing-install select() branch is skipped.
  {
    const clackPath = require.resolve('@clack/prompts');
    const uiPath = require.resolve('../tools/cli/lib/ui');
    const realClack = require('@clack/prompts');
    const origCwd = process.cwd();
    const promptDir = await makeTempDir('s6b-promptinstall');
    const restore = suppressConsole();

    let confirmAnswers = [];
    let confirmIdx = 0;
    // A writable stand-in for the clack module: copy every real export, then
    // override the interactive ones. ui.js's `require('@clack/prompts')` will
    // receive this object once we swap it into require.cache.
    const stubClack = {
      ...realClack,
      text: async () => 'p',
      multiselect: async () => ['claude-code'],
      select: async () => 'fresh',
      confirm: async () => confirmAnswers[confirmIdx++],
      intro: () => {},
      outro: () => {},
      note: () => {},
      log: { ...realClack.log, info: () => {}, warn: () => {} },
    };
    const realClackCacheExports = require.cache[clackPath].exports;

    try {
      require.cache[clackPath].exports = stubClack;
      process.chdir(promptDir);
      delete require.cache[uiPath];
      const ui = require(uiPath); // re-require so the destructure binds stubs
      const u = new ui.UI();
      u.displayBanner = () => {};

      // [install_learning=true, enable_ucg_awareness=true]
      confirmAnswers = [true, true];
      confirmIdx = 0;
      const cfgTrue = await u.promptInstall();
      assert(cfgTrue.enable_ucg_awareness === true, 'confirm()=true -> config.enable_ucg_awareness === true');

      // [install_learning=true, enable_ucg_awareness=false]
      confirmAnswers = [true, false];
      confirmIdx = 0;
      const cfgFalse = await u.promptInstall();
      assert(cfgFalse.enable_ucg_awareness === false, 'confirm()=false -> config.enable_ucg_awareness === false');
    } catch (error) {
      assert(false, 'promptInstall confirm wiring completes without error', error.message + '\n' + error.stack);
    } finally {
      process.chdir(origCwd);
      require.cache[clackPath].exports = realClackCacheExports;
      restore();
      delete require.cache[uiPath]; // restore the unstubbed ui module for later suites
      await fs.remove(promptDir);
    }
  }

  // --- present-only enumeration -> stamped overlays --------------------
  // Anti-vacuous twin: a fifth non-planning skill (bmad-dev-story) present is
  // NOT enrolled (only the four planning targets), and an absent planning skill
  // (bmad-create-epics-and-stories) is skipped. ucg-create-story is always
  // present: UCG's own install copies it before this step.
  {
    const projectDir = await makeTempDir('s6b-present-only');
    try {
      await seedEngine(projectDir);
      // present: bmad-prd, bmad-architecture (+ a non-planning bmad-dev-story);
      // absent: bmad-create-epics-and-stories (ucg-create-story ships with UCG).
      await seedSkills(projectDir, ['bmad-prd', 'bmad-architecture', 'bmad-dev-story']);
      const installer = new Installer();
      const restore = suppressConsole();
      const result = await installer.install({
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'present-only',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
        _action: 'fresh',
      });
      restore();
      assert(result.success === true, 'install returns success');

      const customDir = path.join(projectDir, '_bmad', 'custom');
      const prdPath = path.join(customDir, 'bmad-prd.toml');
      const archPath = path.join(customDir, 'bmad-architecture.toml');
      assert(await fs.pathExists(prdPath), 'bmad-prd.toml written (present skill)');
      assert(await fs.pathExists(archPath), 'bmad-architecture.toml written (present skill)');

      const prdText = await fs.readFile(prdPath, 'utf8');
      assert(prdText.includes('block = "ucg-awareness"'), 'bmad-prd.toml carries [ucg] block = "ucg-awareness"');
      assert(/\[ucg:bmad-prd-\d+\]/.test(prdText), 'bmad-prd.toml carries a persistent_facts entry');
      const archText = await fs.readFile(archPath, 'utf8');
      assert(archText.includes('block = "ucg-awareness"'), 'bmad-architecture.toml carries block = "ucg-awareness"');
      assert(/persistent_facts/.test(archText), 'bmad-architecture.toml carries persistent_facts');

      assert(
        !(await fs.pathExists(path.join(customDir, 'bmad-create-epics-and-stories.toml'))),
        'absent bmad-create-epics-and-stories skipped (no overlay)',
      );
      assert(
        await fs.pathExists(path.join(customDir, 'ucg-create-story.toml')),
        'ucg-create-story.toml written (UCG installs the skill itself)',
      );
      assert(
        !(await fs.pathExists(path.join(customDir, 'bmad-create-story.toml'))),
        'Twin: no overlay for the deprecated bmad-create-story shim',
      );
      assert(
        !(await fs.pathExists(path.join(customDir, 'bmad-dev-story.toml'))),
        'Twin: non-planning bmad-dev-story NOT enrolled (only the four planning targets)',
      );
    } catch (error) {
      assert(false, 'present-only enumeration completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  // --- degrade-not-throw (one fragment throws, another succeeds) -------
  // Stub runStep6bMerge so bmad-prd throws and bmad-architecture succeeds.
  // Anti-vacuous twin is documented below: without the try-catch the throw
  // propagates and install() rejects + no manifest.
  {
    const projectDir = await makeTempDir('s6b-degrade');
    try {
      await seedEngine(projectDir);
      await seedSkills(projectDir, ['bmad-prd', 'bmad-architecture']);
      const installer = new Installer();

      // Capture warnings via the clack log.warn spy.
      const spy = spyClackSinks();
      const origRunner = installer.runStep6bMerge.bind(installer);
      installer.runStep6bMerge = (targetPath, fragmentPath) => {
        if (targetPath.includes('bmad-prd')) {
          throw new Error('simulated bmad-prd merge failure');
        }
        return origRunner(targetPath, fragmentPath); // bmad-architecture really merges
      };

      const restore = suppressConsole();
      const result = await installer.install({
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'degrade',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
        _action: 'fresh',
      });
      restore();
      spy.restore();

      assert(result.success === true, 'install resolves success:true despite a per-fragment failure');
      const manifestPath = path.join(projectDir, '_bmad/_config/ucg-manifest.yaml');
      assert(await fs.pathExists(manifestPath), 'manifest (Step 7) still written after degrade');
      assert(
        await fs.pathExists(path.join(projectDir, '_bmad', 'custom', 'bmad-architecture.toml')),
        'the other fragment (bmad-architecture) still merged',
      );
      const prdWarnings = spy.captured.filter((m) => /bmad-prd/.test(m) && /fail/i.test(m));
      assert(prdWarnings.length === 1, 'exactly one warning recorded for bmad-prd', `found ${prdWarnings.length}`);
    } catch (error) {
      assert(false, 'degrade-not-throw completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  // --- absent resolve_customization.py -> verify-only no-op ---------
  // No engine seeded; assert no _bmad/custom/*.toml, exactly one warning,
  // success true, AND the standalone path intact (formalize_check.py + skill).
  {
    const projectDir = await makeTempDir('s6b-absent-resolve');
    try {
      await seedSkills(projectDir, PLANNING_SKILLS); // skills present, but NO engine
      const installer = new Installer();
      const spy = spyClackSinks();
      const restore = suppressConsole();
      const result = await installer.install({
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'absent-resolve',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
        _action: 'fresh',
      });
      restore();
      spy.restore();

      assert(result.success === true, 'install returns success with absent engine');
      const customDir = path.join(projectDir, '_bmad', 'custom');
      const wrote = (await fs.pathExists(customDir)) ? await fs.readdir(customDir) : [];
      const tomls = wrote.filter((f) => f.endsWith('.toml'));
      assert(tomls.length === 0, 'NO _bmad/custom/*.toml written (no dark write)', `found ${tomls.join(', ')}`);
      const engineWarns = spy.captured.filter((m) => /resolve_customization\.py|customization engine/i.test(m));
      assert(engineWarns.length === 1, 'exactly one absent-engine warning', `found ${engineWarns.length}`);

      // Anti-vacuous twin: standalone verify-only path intact.
      const ucgSkill = path.join(projectDir, '_bmad/ucg/ultracode-goal');
      assert(
        await fs.pathExists(path.join(ucgSkill, 'scripts', 'formalize_check.py')),
        'Twin: formalize_check.py present (verify-only still works)',
      );
      // Sibling of the module, not a child of it. It shipped nested until the
      // IDE skill loader was found to enumerate one level only, which left
      // /ucg-formalize unregistered and therefore not invocable at all.
      assert(
        await fs.pathExists(path.join(projectDir, '_bmad/ucg/ucg-formalize', 'SKILL.md')),
        'Twin: /ucg-formalize skill present in installed tree',
      );
    } catch (error) {
      assert(false, 'absent-resolve completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  // --- BMAD 6.12 engine (merge in config_utils.py) -> every fragment merges --
  // Since 6.11, resolve_customization.py no longer defines deep_merge, so Step 6b
  // reaches the merge through config_utils.structural_merge. Each present
  // planning skill gets its overlay with no warning, and BMAD 6.12's own
  // resolver reads the ucg-create-story facts back. Twin: the same project
  // without config_utils.py warns once per fragment and writes nothing.
  for (const withConfigUtils of [true, false]) {
    const label = withConfigUtils ? 'BMAD 6.12 engine' : 'Twin: BMAD 6.12 engine without config_utils.py';
    const projectDir = await makeTempDir(withConfigUtils ? 's6b-engine-6-12' : 's6b-engine-6-12-broken');
    try {
      await seedEngine(projectDir, ENGINE_6_12);
      if (!withConfigUtils) await fs.remove(path.join(projectDir, '_bmad', 'scripts', 'config_utils.py'));
      await seedSkills(projectDir, PLANNING_SKILLS);
      const installer = new Installer();
      const spy = spyClackSinks();
      const restore = suppressConsole();
      const result = await installer.install({
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'engine-6-12',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
        _action: 'fresh',
      });
      restore();
      spy.restore();

      assert(result.success === true, `${label}: install returns success`);
      const customDir = path.join(projectDir, '_bmad', 'custom');
      const failed = spy.captured.filter((m) => /UCG-awareness shaping for .* failed/.test(m));
      if (withConfigUtils) {
        assert(failed.length === 0, `${label}: no fragment fails`, failed.join('\n'));
        for (const skill of PLANNING_SKILLS) {
          const overlay = path.join(customDir, `${skill}.toml`);
          const text = (await fs.pathExists(overlay)) ? await fs.readFile(overlay, 'utf8') : '';
          assert(new RegExp(`\\[ucg:${skill}-\\d+\\]`).test(text), `${label}: ${skill}.toml carries its stamped facts`);
        }
        const { spawnSync } = require('node:child_process');
        const resolver = path.join(projectDir, '_bmad', 'scripts', 'resolve_customization.py');
        const skillDir = path.join(projectDir, '.claude', 'skills', 'ucg-create-story');
        const proc = spawnSync('uv', ['run', '--script', resolver, '--skill', skillDir, '--key', 'workflow'], {
          cwd: projectDir,
          encoding: 'utf8',
        });
        assert(proc.status === 0, `${label}: BMAD's resolver runs on the merged overlay`, proc.stderr);
        let facts = [];
        try {
          facts = JSON.parse(proc.stdout).workflow.persistent_facts;
        } catch {
          facts = [];
        }
        assert(
          facts.some((fact) => /\[ucg:ucg-create-story-\d+\]/.test(fact)),
          `${label}: the resolved ucg-create-story workflow carries the UCG facts`,
        );
      } else {
        assert(failed.length === PLANNING_SKILLS.length, `${label}: one warning per fragment`, `found ${failed.length}`);
        assert(
          failed.every((m) => m.includes('merge engine missing')),
          `${label}: the warning names the missing engine`,
          failed.join('\n'),
        );
        const wrote = (await fs.pathExists(customDir)) ? await fs.readdir(customDir) : [];
        const tomls = wrote.filter((f) => f.endsWith('.toml'));
        assert(tomls.length === 0, `${label}: no overlay written`, `found ${tomls.join(', ')}`);
      }
    } catch (error) {
      assert(false, `${label} completes without error`, error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  // --- schema-mismatch -> one drift-warning, run still succeeds -----
  {
    const projectDir = await makeTempDir('s6b-schema-mismatch');
    try {
      await seedEngine(projectDir);
      await seedSkills(projectDir, ['bmad-prd', 'bmad-architecture']);
      const installer = new Installer();
      const spy = spyClackSinks();
      const origRunner = installer.runStep6bMerge.bind(installer);
      installer.runStep6bMerge = (targetPath, fragmentPath) => {
        if (targetPath.includes('bmad-prd')) {
          return { status: 'skipped', skipped: 'schema-mismatch', conflicts: [], rows_added: 0, rows_removed: 0 };
        }
        return origRunner(targetPath, fragmentPath);
      };

      const restore = suppressConsole();
      const result = await installer.install({
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'schema-mismatch',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
        _action: 'fresh',
      });
      restore();
      spy.restore();

      assert(result.success === true, 'install returns success on schema-mismatch');
      const driftWarns = spy.captured.filter((m) => /bmad-prd/.test(m) && /drift|schema|persistent_facts/i.test(m));
      assert(driftWarns.length === 1, 'exactly one drift-warning for bmad-prd', `found ${driftWarns.length}`);
      assert(
        !(await fs.pathExists(path.join(projectDir, '_bmad', 'custom', 'bmad-prd.toml'))),
        'schema-mismatch wrote nothing for bmad-prd',
      );
      assert(
        await fs.pathExists(path.join(projectDir, '_bmad', 'custom', 'bmad-architecture.toml')),
        'the other fragment still merged after the mismatch',
      );
    } catch (error) {
      assert(false, 'schema-mismatch completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  // --- idempotent reinstall (byte-identical) + update non-wipe ---------
  {
    const crypto = require('node:crypto');
    const projectDir = await makeTempDir('s6b-idempotent');
    try {
      await seedEngine(projectDir);
      await seedSkills(projectDir, ['bmad-prd', 'bmad-architecture']);
      const installer = new Installer();
      const config = {
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'idempotent',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
        _action: 'fresh',
      };
      const prdPath = path.join(projectDir, '_bmad', 'custom', 'bmad-prd.toml');
      const sha = async () =>
        crypto
          .createHash('sha256')
          .update(await fs.readFile(prdPath))
          .digest('hex');

      let restore = suppressConsole();
      await installer.install({ ...config });
      restore();
      const hash1 = await sha();

      restore = suppressConsole();
      await installer.install({ ...config });
      restore();
      const hash2 = await sha();
      assert(hash1 === hash2, 'reinstall leaves bmad-prd.toml byte-identical');

      // single [ucg] block (no append-duplication zombie)
      const text2 = await fs.readFile(prdPath, 'utf8');
      const ucgBlocks = (text2.match(/^\[ucg\]\s*$/gm) || []).length;
      assert(ucgBlocks === 1, 'exactly one [ucg] block after reinstall (no zombie)', `found ${ucgBlocks}`);

      // Anti-vacuous twin: mutating the overlay content changes the hash.
      await fs.appendFile(prdPath, '\n# tampered\n', 'utf8');
      const hashMut = await sha();
      assert(hashMut !== hash1, 'Twin: mutated content yields a DIFFERENT hash (comparison reads real bytes)');

      // update-action install does not delete _bmad/custom/ user state.
      restore = suppressConsole();
      await installer.install({ projectDir, ucgFolder: '_bmad/ucg', _action: 'update' });
      restore();
      assert(await fs.pathExists(prdPath), 'update-action install preserves _bmad/custom/bmad-prd.toml');
    } catch (error) {
      assert(false, 'idempotent reinstall completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  console.log('');
}

// ============================================================
// Test Suite 8b: Step 6b decline no-op
// ============================================================
//
// The decline path writes nothing: enable_ucg_awareness=false skips Step 6b
// entirely, so merge_customization.py is never spawned and the _bmad/custom/
// file inventory + bytes equal the pre-install set exactly. The positive
// control (=true) proves the no-op is caused by the decline GATE, not an inert
// step. And /ucg-formalize (formalize_check.py) stays invocable after decline
// (verify-without-shape).

/** Snapshot {filename -> sha256(bytes)} of _bmad/custom/*.toml (empty if dir absent). */
async function snapshotCustomToml(projectDir) {
  const crypto = require('node:crypto');
  const customDir = path.join(projectDir, '_bmad', 'custom');
  if (!(await fs.pathExists(customDir))) return {};
  const out = {};
  for (const name of await fs.readdir(customDir)) {
    if (!name.endsWith('.toml')) continue;
    const bytes = await fs.readFile(path.join(customDir, name));
    out[name] = crypto.createHash('sha256').update(bytes).digest('hex');
  }
  return out;
}

/**
 * Whether a kernel script's run is its refusal on native Windows: exit 1, the
 * refusal's words on stderr (the 8.x install command named from package.json),
 * and nothing on stdout.
 */
function isNativeWindowsRefusal(proc) {
  const { name } = require('../package.json');
  const words = ['UCG 9.0.0 does not run on native Windows yet', `npx ${name}@8 install`, 'or work in WSL'];
  const stderr = (proc.stderr || '').split(/\s+/).join(' ');
  return proc.status === 1 && (proc.stdout || '') === '' && words.every((phrase) => stderr.includes(phrase));
}

/** grep-style count of literal `[ucg]` stamp headers under _bmad/custom/. */
async function countUcgStamps(projectDir) {
  const customDir = path.join(projectDir, '_bmad', 'custom');
  if (!(await fs.pathExists(customDir))) return 0;
  let count = 0;
  for (const name of await fs.readdir(customDir)) {
    if (!name.endsWith('.toml')) continue;
    const text = await fs.readFile(path.join(customDir, name), 'utf8');
    count += (text.match(/^\[ucg\]\s*$/gm) || []).length;
  }
  return count;
}

async function testStep6bDeclineNoOp() {
  console.log(`${colors.yellow}Test Suite 8b: Step 6b decline no-op${colors.reset}\n`);

  const { Installer } = require('../tools/cli/lib/installer');
  const { spawnSync } = require('node:child_process');

  // --- enable_ucg_awareness=false writes NOTHING under _bmad/custom/ ----
  {
    const projectDir = await makeTempDir('s8b-decline');
    try {
      await seedEngine(projectDir);
      await seedSkills(projectDir, PLANNING_SKILLS);

      // Pre-install custom-toml inventory (engine + skills present, no UCG yet).
      const before = await snapshotCustomToml(projectDir);

      const installer = new Installer();
      const restore = suppressConsole();
      const result = await installer.install({
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'decline-noop',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: false,
        _action: 'fresh',
      });
      restore();
      assert(result.success === true, 'declined install returns success');

      // Inventory + bytes equal the pre-install set exactly (no UCG file/byte).
      const after = await snapshotCustomToml(projectDir);
      assert(
        JSON.stringify(before) === JSON.stringify(after),
        '_bmad/custom/*.toml inventory + bytes unchanged by a declined install',
        `before=${JSON.stringify(before)} after=${JSON.stringify(after)}`,
      );
      // Zero [ucg] stamps anywhere under _bmad/custom/ (grep -rc '\[ucg\]' == 0).
      assert((await countUcgStamps(projectDir)) === 0, 'zero [ucg] stamps under _bmad/custom/ after decline');

      // /ucg-formalize (formalize_check.py) is still invocable after a
      // decline — the standalone gate path is unaffected (verify-without-shape).
      const formalize = path.join(projectDir, '_bmad', 'ucg', 'ultracode-goal', 'scripts', 'formalize_check.py');
      assert(await fs.pathExists(formalize), 'formalize_check.py installed (standalone gate present after decline)');
      const proc = spawnSync('uv', ['run', '--script', formalize, '--help'], { encoding: 'utf8' });
      // On native Windows every kernel script refuses: there the case asserts the refusal in place of the usage output.
      assert(
        process.platform === 'win32'
          ? isNativeWindowsRefusal(proc)
          : proc.status === 0 && /usage:\s*formalize_check\.py/i.test(proc.stdout),
        'formalize_check.py runs (--help) after decline',
        `status=${proc.status} stderr=${(proc.stderr || '').slice(0, 200)}`,
      );
      // The same start through the test's launcher, which seeds Python's platform to win32 first.
      const launcher = path.join(__dirname, 'fixtures', 'native-windows', 'launch_as.py');
      const seeded = spawnSync('uv', ['run', '--script', launcher, 'win32', formalize, '--help'], { encoding: 'utf8' });
      assert(
        isNativeWindowsRefusal(seeded),
        'formalize_check.py refuses (--help) on native Windows after decline',
        `status=${seeded.status} stdout=${(seeded.stdout || '').slice(0, 200)} stderr=${(seeded.stderr || '').slice(0, 300)}`,
      );
    } catch (error) {
      assert(false, 'decline no-op completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  // --- positive-control twin: the SAME harness with =true DOES create at
  //     least one _bmad/custom/{skill}.toml carrying an [ucg] stamp — proving
  //     the no-op above is caused by the decline gate, not an inert Step 6b. ---
  {
    const projectDir = await makeTempDir('s8b-accept');
    try {
      await seedEngine(projectDir);
      await seedSkills(projectDir, PLANNING_SKILLS);

      const installer = new Installer();
      const restore = suppressConsole();
      const result = await installer.install({
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'accept-control',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
        _action: 'fresh',
      });
      restore();
      assert(result.success === true, 'Twin: accepted install returns success');

      const after = await snapshotCustomToml(projectDir);
      const wroteToml = Object.keys(after);
      assert(
        wroteToml.length > 0,
        'Twin: accept (=true) DOES create at least one _bmad/custom/{skill}.toml',
        `wrote=${wroteToml.join(', ')}`,
      );
      assert(
        (await countUcgStamps(projectDir)) >= 1,
        'Twin: at least one [ucg] stamp under _bmad/custom/ when accepted (gate, not inert step)',
      );
    } catch (error) {
      assert(false, 'positive-control completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  console.log('');
}

// ============================================================
// Test Suite 8c: Anti-zombie reinstall integration test
// ============================================================
//
// Drives the REAL installer reinstall PATH end-to-end — installer.install()
// with _action='update', which runs `fs.remove(ucgDir)` (installer.js:50, skill
// tree only) then copySrcFiles then the gated Step-6b UCG-awareness merge —
// N>=3 times against a temp project, and asserts the injected persistent_facts
// content stays byte-stable in the un-wiped _bmad/custom/ overlay. DISTINCT
// from Suite 8's single byte-identical reinstall and from the
// merge_customization.py UNIT idempotency test: this proves the
// fs.remove-then-recopy flow does not zombie-duplicate, refresh a stale
// [ucg].version, or clobber human content across N installer runs.
//
// Framework note: there is no Vitest in this repo (the story spec's
// "Vitest/Node" file is corrected); this is a plain node Suite wired into the
// existing `npm run test:cli`, using the same assert()/suppressConsole()/temp-
// project/seedEngine/seedSkills helpers as Suite 8.

const REINSTALL_FRAGMENTS_DIR = path.join(REPO_ROOT, 'skills', 'ultracode-goal', 'assets', 'ucg-awareness');
// The per-directive id marker carried by every UCG-stamped persistent_facts
// string, e.g. "[ucg:bmad-prd-01]" — same shape as merge_customization.py's
// UCG_MARKER. Count/strip/match assertions key off THIS marker + the [ucg]
// stamp, never off a per-item version (which the overlay format does not define).
const UCG_ITEM_MARKER = /\[ucg:[a-z0-9-]+-\d+\]/;

/**
 * Parse a TOML file via python3's stdlib tomllib and return the JS object.
 * Fail-CLOSED (fail-loud, mirrors gate_eval.py:201-203 posture): a
 * non-zero exit, an unreadable/garbled file, or unparseable JSON THROWS — never
 * silently returns {} — so an absent/garbled overlay can never make a byte-
 * stability assertion trivially true.
 */
function parseTomlViaPython(tomlPath) {
  const { spawnSync } = require('node:child_process');
  const code = [
    'import tomllib, json, sys',
    'p = sys.argv[1]',
    'with open(p, "rb") as fh:',
    '    data = tomllib.load(fh)',
    'sys.stdout.write(json.dumps(data))',
  ].join('\n');
  const proc = spawnSync('python3', ['-c', code, tomlPath], { encoding: 'utf8' });
  if (proc.status !== 0) {
    throw new Error(`parseTomlViaPython failed (status=${proc.status}) for ${tomlPath}: ${(proc.stderr || '').trim()}`);
  }
  try {
    return JSON.parse(proc.stdout);
  } catch (error) {
    throw new Error(`parseTomlViaPython got unparseable JSON for ${tomlPath}: ${error.message}`);
  }
}

/**
 * Serialize a JS object to TOML text via tomli-w (the same writer
 * merge_customization.py uses), so fixtures round-trip byte-cleanly through
 * tomllib. Runs `uv run --with tomli-w` (uv is the merge tool's own runner).
 * Throws on any non-zero exit (fail-loud fixture setup, not a silent skip).
 */
function serializeTomlViaPython(obj) {
  const { spawnSync } = require('node:child_process');
  const code = ['import json, sys, tomli_w', 'data = json.load(sys.stdin)', 'sys.stdout.write(tomli_w.dumps(data))'].join('\n');
  // `python` (not `python3`): uv's ephemeral env exposes `python`, and on
  // Windows there is no `python3` in it — `python3` would fall through to a
  // different interpreter that lacks the `--with tomli-w` package.
  const proc = spawnSync('uv', ['run', '--with', 'tomli-w', 'python', '-c', code], {
    encoding: 'utf8',
    input: JSON.stringify(obj),
  });
  if (proc.status !== 0) {
    throw new Error(`serializeTomlViaPython failed (status=${proc.status}): ${(proc.stderr || '').trim()}`);
  }
  return proc.stdout;
}

/** workflow.persistent_facts as an array (fail-closed: throws if not an array). */
function persistentFacts(parsed) {
  const facts = parsed?.workflow?.persistent_facts;
  if (!Array.isArray(facts)) {
    throw new TypeError(`expected workflow.persistent_facts array, got ${JSON.stringify(facts)}`);
  }
  return facts;
}

/** The UCG-stamped subset: persistent_facts strings carrying a [ucg:<id>] marker. */
function stampedItems(facts) {
  return facts.filter((f) => typeof f === 'string' && UCG_ITEM_MARKER.test(f));
}

/** The non-UCG (human-owned) subset: facts with NO [ucg:<id>] marker. */
function nonStampedItems(facts) {
  return facts.filter((f) => typeof f !== 'string' || !UCG_ITEM_MARKER.test(f));
}

/** Count UCG-stamped persistent_facts items. */
function countStampedItems(facts) {
  return stampedItems(facts).length;
}

/** Read the shipped fragment's items + block-level [ucg].version (source of truth). */
function readFragment(skill) {
  const parsed = parseTomlViaPython(path.join(REINSTALL_FRAGMENTS_DIR, `${skill}.toml`));
  const items = Array.isArray(parsed.persistent_facts) ? parsed.persistent_facts : [];
  const version = parsed.ucg?.version;
  return { items, version, count: items.length };
}

/** sha256 of a file's raw bytes. */
async function sha256File(filePath) {
  const crypto = require('node:crypto');
  return crypto
    .createHash('sha256')
    .update(await fs.readFile(filePath))
    .digest('hex');
}

function jsonEqual(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

// Twins are guarded negative paths: skip-by-default, opt in via env flag so
// each assertion is proven to FLAG a hollow implementation (the predicate is
// discriminating, not vacuously satisfied by a no-op installer). They mutate an
// in-memory copy of the REAL post-install parse to model a hollow merge, then
// assert the assertion's predicate catches the mutant.
const TWINS_ENABLED = process.env.UCG_REINSTALL_TWINS === '1';

async function twin(name, fn) {
  if (!TWINS_ENABLED) {
    console.log(`${colors.dim}  ↳ twin skipped (set UCG_REINSTALL_TWINS=1): ${name}${colors.reset}`);
    return;
  }
  await fn();
}

async function testReinstallAntiZombie() {
  console.log(`${colors.yellow}Test Suite 8c: Anti-zombie reinstall${colors.reset}\n`);

  const { Installer } = require('../tools/cli/lib/installer');
  const SKILL = 'bmad-prd'; // a targeted planning fragment with a real overlay
  const N = 3; // N>=3 consecutive installer-driven reinstalls
  const fragment = readFragment(SKILL);

  // Guard: the fragment itself must ship a non-empty stamped set, else every
  // count/deep-equal assertion below would be vacuously satisfiable.
  assert(fragment.count >= 1, 'PRE: shipped fragment ships >=1 stamped item', `count=${fragment.count}`);
  assert(typeof fragment.version === 'string' && fragment.version.length > 0, 'PRE: fragment carries a block-level [ucg].version');

  // --- byte-stable SHA-256 across N installer reinstalls --------------
  {
    const projectDir = await makeTempDir('s8c-bytestable');
    try {
      await seedEngine(projectDir);
      await seedSkills(projectDir, [SKILL]); // at least one present planning workflow
      const installer = new Installer();
      const customToml = path.join(projectDir, '_bmad', 'custom', `${SKILL}.toml`);
      const baseConfig = {
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'reinstall-bytestable',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
      };

      // Run 1 (fresh) seeds the overlay; runs 2..N drive the update reinstall
      // path (fs.remove(ucgDir) at installer.js:50, then Step-6b merge).
      const hashes = [];
      for (let run = 1; run <= N; run++) {
        const restore = suppressConsole();
        const result = await installer.install({ ...baseConfig, _action: run === 1 ? 'fresh' : 'update' });
        restore();
        assert(result.success === true, `installer run ${run} returns success`);
        assert(await fs.pathExists(customToml), `_bmad/custom/${SKILL}.toml present after run ${run} (overlay never wiped)`);
        hashes.push(await sha256File(customToml));
      }

      // The merge target is the un-wiped overlay: byte-identical run 2..N.
      assert(hashes[1] === hashes[2], `sha256(${SKILL}.toml) byte-identical run 2 === run ${N}`, `run2=${hashes[1]} runN=${hashes[2]}`);
      assert(
        hashes.slice(1).every((h) => h === hashes[1]),
        'every reinstall run 2..N is byte-identical (anti-zombie convergence)',
        `hashes=${JSON.stringify(hashes)}`,
      );

      // Anti-vacuous: prove the installer actually WROTE a non-empty overlay
      // (not a no-op installer that never touches persistent_facts at all).
      const facts = persistentFacts(parseTomlViaPython(customToml));
      assert(countStampedItems(facts) >= 1, 'overlay carries >=1 stamped item (installer is not a no-op writer)');

      // Twin: a hand-injected duplicate stamped item before a run, OR an
      // append-without-strip merge, makes hashes diverge / item count grow.
      // Modeled in-memory: an append-without-strip hollow merge would yield a
      // distinct byte image (more items) -> a DIFFERENT hash; the byte-stability equality
      // assertion would then fail. Proven by detecting the mutant.
      await twin('append-without-strip diverges hashes', () => {
        const crypto = require('node:crypto');
        const realBytes = JSON.stringify(facts);
        const hollowBytes = JSON.stringify([...facts, ...stampedItems(facts)]); // append, no strip
        const realHash = crypto.createHash('sha256').update(realBytes).digest('hex');
        const hollowHash = crypto.createHash('sha256').update(hollowBytes).digest('hex');
        assert(realHash !== hollowHash, 'Twin: append-without-strip yields a DIFFERENT image -> byte-stability equality would fail');
        assert(
          countStampedItems([...facts, ...stampedItems(facts)]) > fragment.count,
          'Twin: append-without-strip grows the stamped count past the fragment count',
        );
      });
    } catch (error) {
      assert(false, 'byte-stable reinstall completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  // --- stamped item count == fragment count (1x, never Nx/2x) ---------
  {
    const projectDir = await makeTempDir('s8c-count');
    try {
      await seedEngine(projectDir);
      await seedSkills(projectDir, [SKILL]);
      const installer = new Installer();
      const customToml = path.join(projectDir, '_bmad', 'custom', `${SKILL}.toml`);
      const baseConfig = {
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'reinstall-count',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
      };

      for (let run = 1; run <= N; run++) {
        const restore = suppressConsole();
        await installer.install({ ...baseConfig, _action: run === 1 ? 'fresh' : 'update' });
        restore();
        const parsed = parseTomlViaPython(customToml);
        const facts = persistentFacts(parsed);
        const count = countStampedItems(facts);
        assert(
          count === fragment.count,
          `no append-duplication across N installs: stamped count === fragment count after run ${run}`,
          `count=${count} fragment=${fragment.count}`,
        );
        // Owned by the [ucg] block: managed=true, block='ucg-awareness'.
        assert(parsed.ucg?.managed === true && parsed.ucg?.block === 'ucg-awareness', `[ucg] block owns the stamped set after run ${run}`);
      }

      // Twin: pre-seed TWO identical stamped items (a prior zombie) BEFORE a
      // run; the strip-then-reappend collapses them to exactly 1x. An append-
      // only hollow merge would stay >=2 and fail. We prove BOTH halves:
      //   (a) the real installer collapses a pre-seeded zombie to 1x;
      //   (b) an append-only mutant of the same input stays >2 (predicate catches it).
      await twin('pre-seeded zombie collapses to 1x; append-only mutant stays >=2', async () => {
        const zombieDir = await makeTempDir('s8c-count-zombie');
        try {
          await seedEngine(zombieDir);
          await seedSkills(zombieDir, [SKILL]);
          const zInstaller = new Installer();
          const zToml = path.join(zombieDir, '_bmad', 'custom', `${SKILL}.toml`);
          // Fresh install to seed the overlay.
          let r = suppressConsole();
          await zInstaller.install({ ...baseConfig, projectDir: zombieDir, _action: 'fresh' });
          r();
          // Hand-inject a DUPLICATE of the first stamped item (simulate a zombie).
          const seeded = parseTomlViaPython(zToml);
          const dupItem = stampedItems(persistentFacts(seeded))[0];
          seeded.workflow.persistent_facts.push(dupItem);
          await fs.writeFile(zToml, serializeTomlViaPython(seeded), 'utf8');
          const preCount = countStampedItems(persistentFacts(parseTomlViaPython(zToml)));
          assert(preCount > fragment.count, 'Twin: pre-seeded overlay has a zombie duplicate (> fragment count)', `preCount=${preCount}`);
          // The append-only HOLLOW predicate would leave it >fragment; assert that.
          const hollowAppendOnly = [...persistentFacts(parseTomlViaPython(zToml)), ...fragment.items];
          assert(
            countStampedItems(hollowAppendOnly) > fragment.count,
            'Twin: an append-only (no-strip) merge keeps the zombie -> count stays >1x (predicate catches it)',
          );
          // The REAL installer reinstall collapses it back to exactly 1x.
          r = suppressConsole();
          await zInstaller.install({ ...baseConfig, projectDir: zombieDir, _action: 'update' });
          r();
          const postCount = countStampedItems(persistentFacts(parseTomlViaPython(zToml)));
          assert(
            postCount === fragment.count,
            'Twin: real installer collapses the pre-seeded zombie back to exactly 1x',
            `postCount=${postCount}`,
          );
        } finally {
          await fs.remove(zombieDir);
        }
      });
    } catch (error) {
      assert(false, 'stamped-count completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  // --- stale block-level [ucg].version is refreshed in place ----------
  {
    const projectDir = await makeTempDir('s8c-stale');
    try {
      await seedEngine(projectDir);
      await seedSkills(projectDir, [SKILL]);
      const installer = new Installer();
      const customToml = path.join(projectDir, '_bmad', 'custom', `${SKILL}.toml`);
      const baseConfig = {
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'reinstall-stale',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
      };

      // Seed the overlay with a UCG block whose block-level [ucg].version is
      // STALE plus matching stamped items AND a prior-build stamped item whose
      // marker (bmad-prd-99) the current fragment no longer ships — so an
      // over-narrow strip would zombie it.
      const STALE = '0.0.0-stale';
      const staleItem = 'Stale prior-build UCG fact no longer shipped. [ucg:bmad-prd-99]';
      const seedDoc = {
        workflow: {
          persistent_facts: [...fragment.items.slice(0, 1), staleItem],
        },
        ucg: {
          managed: true,
          version: STALE,
          block: 'ucg-awareness',
          installed_at: '2020-01-01T00:00:00Z',
        },
      };
      await fs.ensureDir(path.dirname(customToml));
      await fs.writeFile(customToml, serializeTomlViaPython(seedDoc), 'utf8');

      // Drive the update reinstall path.
      const restore = suppressConsole();
      const result = await installer.install({ ...baseConfig, _action: 'update' });
      restore();
      assert(result.success === true, 'installer reinstall over a stale block returns success');

      const parsed = parseTomlViaPython(customToml);
      const facts = persistentFacts(parsed);
      const rawText = await fs.readFile(customToml, 'utf8');

      // (a) [ucg].version refreshed to current; the stale scalar is gone.
      assert(
        parsed.ucg?.version === fragment.version,
        'stale version block is refreshed not duplicated (a): [ucg].version === current fragment version',
        `got=${parsed.ucg?.version} want=${fragment.version}`,
      );
      assert(!rawText.includes(STALE), `(a): the literal '${STALE}' scalar is absent from the resolved overlay`);

      // (b) the stamped-item subset (by marker) deep-equals the fragment items.
      assert(
        jsonEqual(stampedItems(facts), fragment.items),
        '(b): stamped-item subset deep-equals the current fragment items',
        `got=${JSON.stringify(stampedItems(facts))}`,
      );
      assert(
        !stampedItems(facts).some((s) => s.includes('[ucg:bmad-prd-99]')),
        '(b): the stale cross-build marked item (bmad-prd-99) was stripped (no zombie)',
      );

      // (c) total stamped count === fragment count (no stale+current pile-up).
      assert(
        countStampedItems(facts) === fragment.count,
        '(c): total stamped count === fragment count (1x, no pile-up)',
        `count=${countStampedItems(facts)} fragment=${fragment.count}`,
      );

      // Twin A: version-stamp NOT refreshed (write new items, leave [ucg].version
      // stale) -> assertion (a) fails. Twin B: over-narrow same-marker-only strip
      // leaves cross-build items -> count = 2x, assertion (c) fails.
      await twin('un-refreshed version stamp / over-narrow strip are caught', () => {
        // Twin A: hollow merge refreshes items but zombies the version scalar.
        const hollowA = { ...parsed, ucg: { ...parsed.ucg, version: STALE } };
        assert(hollowA.ucg.version !== fragment.version, 'Twin A: un-refreshed [ucg].version (still stale) -> assertion (a) would fail');

        // Twin B: over-narrow strip keeps the prior-build marked item alongside
        // the fresh ones -> stamped count = fragment + 1 (>1x).
        const hollowB = [...fragment.items, staleItem];
        assert(
          countStampedItems(hollowB) > fragment.count,
          'Twin B: over-narrow same-marker-only strip zombies cross-build item -> count >1x, assertion (c) would fail',
        );
      });
    } catch (error) {
      assert(false, 'stale-version refresh completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  // --- human / non-UCG content byte-stable across N reinstalls --------
  {
    const projectDir = await makeTempDir('s8c-human');
    try {
      await seedEngine(projectDir);
      await seedSkills(projectDir, [SKILL]);
      const installer = new Installer();
      const customToml = path.join(projectDir, '_bmad', 'custom', `${SKILL}.toml`);
      const baseConfig = {
        projectDir,
        ucgFolder: '_bmad/ucg',
        project_name: 'reinstall-human',
        ides: ['claude-code'],
        install_learning: false,
        enable_ucg_awareness: true,
      };

      // Seed a human non-UCG persistent_facts item (no marker) + a human scalar
      // BEFORE the first reinstall, alongside one stamped item so a real merge
      // touches the array.
      const HUMAN_ITEM = 'Human-authored guardrail with no UCG marker; must survive byte-identical.';
      const HUMAN_SCALAR = 'do-not-touch-me';
      const seedDoc = {
        workflow: {
          persistent_facts: [HUMAN_ITEM, ...fragment.items.slice(0, 1)],
        },
        human_scalar: HUMAN_SCALAR,
        ucg: {
          managed: true,
          version: fragment.version,
          block: 'ucg-awareness',
          installed_at: '2026-06-25T00:00:00Z',
        },
      };
      await fs.ensureDir(path.dirname(customToml));
      await fs.writeFile(customToml, serializeTomlViaPython(seedDoc), 'utf8');

      for (let run = 1; run <= N; run++) {
        const restore = suppressConsole();
        await installer.install({ ...baseConfig, _action: 'update' });
        restore();
        const parsed = parseTomlViaPython(customToml);
        const facts = persistentFacts(parsed);
        // The human non-stamped subset is byte/value-stable (deep-equal).
        assert(
          jsonEqual(nonStampedItems(facts), [HUMAN_ITEM]),
          `human content byte-stable across N installs: non-stamped item preserved after run ${run}`,
          `got=${JSON.stringify(nonStampedItems(facts))}`,
        );
        assert(parsed.human_scalar === HUMAN_SCALAR, `human scalar preserved after run ${run}`, `got=${parsed.human_scalar}`);
      }

      // Twin: a drop-and-rewrite-all merge (rewrites the whole array) drops or
      // reorders the human item -> deep-equal breaks. Modeled: a hollow merge
      // that writes ONLY the fragment items (dropping human content) fails the
      // deep-equal predicate.
      await twin('drop-and-rewrite-all clobbers human content', () => {
        const facts = persistentFacts(parseTomlViaPython(customToml));
        const hollowRewriteAll = [...fragment.items]; // drops the human item entirely
        assert(
          !jsonEqual(nonStampedItems(hollowRewriteAll), [HUMAN_ITEM]),
          'Twin: drop-and-rewrite-all loses the human item -> deep-equal would fail (predicate catches it)',
        );
        // sanity: the real merge kept it (the predicate is satisfiable, not always-false)
        assert(jsonEqual(nonStampedItems(facts), [HUMAN_ITEM]), 'Twin: control — the real merge DID preserve the human item');
      });
    } catch (error) {
      assert(false, 'human-content preservation completes without error', error.message + '\n' + error.stack);
    } finally {
      await fs.remove(projectDir);
    }
  }

  console.log('');
}

// ============================================================
// Native Windows: install and update refuse, the rest works
// ============================================================
//
// UCG 9.0.0 does not run on native Windows yet. There `install` and `update`
// refuse in the command itself, before the first prompt and before they read
// or write anything in the project, and exit 1; `status`, `uninstall`,
// `--version` and `--help` work, and the CLI starts no version check, so it
// prints no update notice. Where `status` or `uninstall` would tell the user
// to run `install` or `update`, it names the refusal's ways out instead. Each case starts the CLI as a process of its own
// through test/fixtures/native-windows/launch-cli-as.js, which defines
// process.platform before it loads the CLI and serves the registry's answer
// for the version check, so no case reaches the real npm registry. A case
// that needs a mutant builds a copy of the CLI in a temporary folder. Nothing
// here loads tools/cli/native-windows.js: each case starts the CLI, or reads
// the installer's files, inside its own body.

const NATIVE_WINDOWS_FIXTURES = path.join(__dirname, 'fixtures', 'native-windows');
const CLI_LAUNCHER = path.join(NATIVE_WINDOWS_FIXTURES, 'launch-cli-as.js');
const INSTALL_8X = path.join(NATIVE_WINDOWS_FIXTURES, 'install-8x.json');
const REAL_CLI = path.join(REPO_ROOT, 'tools', 'cli', 'ucg-cli.js');
// The registry's answer the launcher serves: a version above any the package carries.
const NEWER_VERSION = '999.0.0';
const UPDATE_NOTICE = 'Update available';
const REFUSAL_OPENING = 'UCG 9.0.0 does not run on native Windows yet';
const UNCHANGED_SENTENCE = 'An 8.x install already in this project was not changed.';

const REFUSES = 'install and update refuse on native Windows and change nothing';
const TWIN_REACHES_PROMPT = 'Twin: without its refusal, install on native Windows reaches the prompt';
const WAYS_OUT = 'the native Windows refusal names the 8.x install command and the ways out';
const OTHERS_WORK = 'status, uninstall, version and help work on native Windows and print no update notice';
const NO_LIBRARY_REFUSAL = "the installer's library holds no platform refusal";

/** Report a case that does not run on this platform, without counting it. */
function skip(testName, reason) {
  console.log(`${colors.dim}- ${testName} (skipped: ${reason})${colors.reset}`);
}

/** A new, empty temporary folder. */
async function freshDir(label) {
  return fs.mkdtemp(path.join(os.tmpdir(), `ucg-test-${label}-`));
}

// eslint-disable-next-line no-control-regex -- stripping ANSI colour codes
const COLOUR_CODE = /\u001B\[[\d;?]*[A-Za-z]/g;

/** Text with its colour codes removed and each run of whitespace read as one space. */
function oneLine(text) {
  return (text || '').replaceAll(COLOUR_CODE, '').split(/\s+/).join(' ').trim();
}

/**
 * Start `cli` through the launcher with `args`, in the folder `cwd`, as if
 * Node ran on `platform` (`-` leaves Node's own), the registry answering
 * NEWER_VERSION. The addresses the run requested are read from a file kept
 * outside `cwd`, so the project folder sees nothing of the launcher.
 */
async function startCliAs(platform, args, cwd, cli = REAL_CLI) {
  const { spawnSync } = require('node:child_process');
  const side = await freshDir('nw-requests');
  const requestsFile = path.join(side, 'requests.txt');
  try {
    const proc = spawnSync(process.execPath, [CLI_LAUNCHER, platform, NEWER_VERSION, requestsFile, cli, ...args], {
      cwd,
      encoding: 'utf8',
      input: '',
      timeout: 60_000,
    });
    const requests = (await fs.pathExists(requestsFile)) ? (await fs.readFile(requestsFile, 'utf8')).split('\n').filter(Boolean) : [];
    return { status: proc.status, signal: proc.signal, stdout: proc.stdout || '', stderr: proc.stderr || '', requests };
  } finally {
    await fs.remove(side);
  }
}

/** Each file under `dir` with the sha256 of its bytes, and each folder, in a stable order. */
async function treeSnapshot(dir) {
  const crypto = require('node:crypto');
  const entries = [];
  async function walk(current) {
    for (const entry of await fs.readdir(current, { withFileTypes: true })) {
      const full = path.join(current, entry.name);
      const relative = path.relative(dir, full).split(path.sep).join('/');
      if (entry.isDirectory()) {
        entries.push(`${relative}/`);
        await walk(full);
      } else {
        entries.push(
          `${relative} ${crypto
            .createHash('sha256')
            .update(await fs.readFile(full))
            .digest('hex')}`,
        );
      }
    }
  }
  await walk(dir);
  return entries.toSorted();
}

/** Write the 8.x install of test/fixtures/native-windows/install-8x.json into `dir`. */
async function writeInstall8x(dir) {
  const { files } = await fs.readJson(INSTALL_8X);
  for (const [relative, text] of Object.entries(files)) {
    await fs.outputFile(path.join(dir, ...relative.split('/')), text, 'utf8');
  }
}

const PROJECT_FOLDERS = {
  'an empty folder': async () => {},
  'a folder with an 8.x install': writeInstall8x,
};

/**
 * What is wrong with a run of `command` that should be its refusal on native
 * Windows: an exit status other than 1, anything on stdout (the banner or a
 * prompt, which come first otherwise), no refusal on stderr, or a change to
 * the project folder, whose snapshots `before` and `after` are.
 */
function refusalProblems(command, run, before, after) {
  const problems = [];
  if (run.status !== 1) problems.push(`${command} exits ${run.status}${run.signal ? ` (${run.signal})` : ''}, not 1`);
  if (run.stdout !== '') problems.push(`${command} prints on stdout before it stops: ${oneLine(run.stdout).slice(0, 160)}`);
  if (!oneLine(run.stderr).includes(REFUSAL_OPENING)) problems.push(`${command} prints no refusal on stderr`);
  if (JSON.stringify(before) !== JSON.stringify(after)) {
    const added = after.filter((entry) => !before.includes(entry));
    const gone = before.filter((entry) => !after.includes(entry));
    problems.push(
      `${command} changed the project folder (new or changed: ${added.join(', ') || 'none'}; gone or changed: ${gone.join(', ') || 'none'})`,
    );
  }
  return problems;
}

/** Start `command` in a new project folder of the kind `folder` names, and judge it as a refusal. */
async function refusalCase(command, folder, { cli = REAL_CLI, platform = 'win32' } = {}) {
  const dir = await freshDir('nw-project');
  try {
    await PROJECT_FOLDERS[folder](dir);
    const before = await treeSnapshot(dir);
    const run = await startCliAs(platform, [command], dir, cli);
    const after = await treeSnapshot(dir);
    return { run, problems: refusalProblems(command, run, before, after) };
  } finally {
    await fs.remove(dir);
  }
}

/**
 * A copy of the CLI in a temporary folder, beside a copy of package.json and
 * a link to the repository's node_modules, for a case that runs a mutant.
 */
async function copyCli() {
  const root = await freshDir('nw-cli-copy');
  await fs.copy(path.join(REPO_ROOT, 'tools', 'cli'), path.join(root, 'tools', 'cli'));
  await fs.copy(path.join(REPO_ROOT, 'package.json'), path.join(root, 'package.json'));
  await fs.symlink(path.join(REPO_ROOT, 'node_modules'), path.join(root, 'node_modules'), 'junction');
  return { root, cli: path.join(root, 'tools', 'cli', 'ucg-cli.js') };
}

async function removeCliCopy(copy) {
  await fs.unlink(path.join(copy.root, 'node_modules'));
  await fs.remove(copy.root);
}

/** Rewrite the file `relative` (below tools/cli/) of a copy with `change`; whether the text changed. */
async function mutateCopy(root, relative, change) {
  const file = path.join(root, 'tools', 'cli', ...relative.split('/'));
  const source = (await fs.readFile(file, 'utf8')).replaceAll('\r\n', '\n');
  const mutant = change(source);
  await fs.writeFile(file, mutant, 'utf8');
  return mutant !== source;
}

// The statement of the install and update commands that refuses on native Windows.
const REFUSAL_STATEMENT = /^[ \t]*if \(nativeWindows\.isNativeWindows\(\)\)[^\n]*\n/m;

async function testNativeWindowsRefusal() {
  console.log(`${colors.yellow}Test Suite: native Windows, install and update refuse${colors.reset}\n`);
  const all = [];
  for (const command of ['install', 'update']) {
    for (const folder of Object.keys(PROJECT_FOLDERS)) {
      const { problems } = await refusalCase(command, folder);
      all.push(...problems);
      assert(problems.length === 0, `${REFUSES} [${command}, ${folder}]`, problems.join('; '));
    }
  }
  // On the Windows leg the CLI also starts with Node's own platform, as a user starts it there.
  for (const command of ['install', 'update']) {
    for (const folder of Object.keys(PROJECT_FOLDERS)) {
      const title = `${REFUSES} [${command}, ${folder}, started for real]`;
      if (process.platform !== 'win32') {
        skip(title, 'runs on native Windows only');
        continue;
      }
      const { problems } = await refusalCase(command, folder, { platform: '-' });
      all.push(...problems);
      assert(problems.length === 0, title, problems.join('; '));
    }
  }
  assert(all.length === 0, REFUSES, all.join('; '));

  // An update that writes into the 8.x install before it refuses changes the project.
  const copy = await copyCli();
  try {
    const seeded = await mutateCopy(copy.root, 'commands/update.js', (source) =>
      source.replace(REFUSAL_STATEMENT, (line) => `    require('node:fs').appendFileSync('_bmad/ucg/VERSION', '.1');\n${line}`),
    );
    const { problems } = await refusalCase('update', 'a folder with an 8.x install', { cli: copy.cli });
    assert(
      seeded && problems.some((problem) => problem.startsWith('update changed the project folder')),
      `${REFUSES}, seeded: update writing into the 8.x install before it refuses`,
      `seeded: ${seeded}; reported: ${problems.join('; ') || 'nothing'}`,
    );
  } finally {
    await removeCliCopy(copy);
  }
  console.log('');
}

// What the refusal check reports of a run that is no refusal: its exit, its stdout and its stderr.
const NO_REFUSAL_REPORTED = ['install exits 0, not 1', 'install prints on stdout before it stops', 'install prints no refusal on stderr'];

async function testNativeWindowsTwin() {
  console.log(`${colors.yellow}Test Suite: native Windows, the refusal's twin${colors.reset}\n`);
  const copy = await copyCli();
  try {
    const removed = await mutateCopy(copy.root, 'commands/install.js', (source) => source.replace(REFUSAL_STATEMENT, ''));
    const { run, problems } = await refusalCase('install', 'an empty folder', { cli: copy.cli });
    const reached = oneLine(run.stdout).includes('Project name:');
    const reported = NO_REFUSAL_REPORTED.every((opening) => problems.some((problem) => problem.startsWith(opening)));
    assert(
      removed && reached && reported,
      TWIN_REACHES_PROMPT,
      `refusal taken out: ${removed}; first prompt reached: ${reached}; the refusal check reports: ${problems.join('; ') || 'nothing'}`,
    );
  } finally {
    await removeCliCopy(copy);
  }
  console.log('');
}

/** The refusal of skills/ultracode-goal/scripts/lib/native_windows.py, whose text is `source`, or null. */
function kernelRefusal(source) {
  const tracker = /^ISSUE_TRACKER = "([^"]+)"$/m.exec(source);
  const block = /^REFUSAL = \(\n([\s\S]*?)\n\)$/m.exec(source);
  if (!tracker || !block) return null;
  const parts = block[1].split('\n').map((line) => /^\s*f?"((?:[^"\\]|\\.)*)"\s*$/.exec(line));
  if (parts.some((part) => !part)) return null;
  return parts
    .map((part) => part[1])
    .join('')
    .replace('{ISSUE_TRACKER}', tracker[1]);
}

/**
 * What is wrong with `text`, what `command` printed on stderr, as the
 * refusal's ways out: package.json must have one bin, named after the
 * package, and `text` must hold the kernel scripts' refusal (`kernel`) word
 * for word and each way out.
 */
function waysOutProblems(command, text, pkg, kernel) {
  const problems = [];
  const bins = Object.keys(pkg.bin || {});
  if (bins.length !== 1 || bins[0] !== pkg.name) problems.push(`package.json has the bins ${bins.join(', ')}, not one named ${pkg.name}`);
  if (kernel === null) problems.push('lib/native_windows.py holds no REFUSAL this test can read');
  const phrases = [
    ["the kernel scripts' refusal, word for word", kernel === null ? null : oneLine(kernel)],
    ['the last 8.x release', 'stay on the last 8.x release'],
    ['the 8.x install command', `install it with \`npx ${pkg.name}@8 install\``],
    ['WSL', 'or work in WSL'],
    ['the issue tracker package.json names under bugs', pkg.bugs && pkg.bugs.url],
    ['that an 8.x install already in this project was not changed', UNCHANGED_SENTENCE],
  ];
  for (const [what, phrase] of phrases) {
    if (phrase && !text.includes(phrase)) problems.push(`${command} does not name ${what}`);
    if (!phrase) problems.push(`no words to look for: ${what}`);
  }
  return problems;
}

/** Each seeded case: how it changes package.json, the kernel script or the words printed, and the line it expects. */
const WAYS_OUT_SEEDS = {
  'a second bin in package.json': {
    pkg: (pkg) => ({ ...pkg, bin: { ...pkg.bin, 'sample-tool': 'tools/sample-tool.js' } }),
    expected: 'package.json has the bins',
  },
  'a bin named apart from the package': {
    pkg: (pkg) => ({ ...pkg, bin: { 'sample-tool': 'tools/ucg-npx-wrapper.js' } }),
    expected: 'package.json has the bins sample-tool, not one named',
  },
  'no issue tracker in package.json': {
    pkg: (pkg) => ({ ...pkg, bugs: undefined }),
    expected: 'no words to look for: the issue tracker package.json names under bugs',
  },
  'a kernel script without its issue tracker': {
    kernel: (source) => source.replace(/^ISSUE_TRACKER = .*$/m, ''),
    expected: 'lib/native_windows.py holds no REFUSAL this test can read',
  },
  'a kernel script without its refusal': {
    kernel: (source) => source.replace(/^REFUSAL = \(/m, 'MESSAGE = ('),
    expected: 'lib/native_windows.py holds no REFUSAL this test can read',
  },
  'a kernel refusal with a line this test cannot read': {
    kernel: (source) => source.replace(/^REFUSAL = \(\n/m, '$&    SAMPLE_PREFIX\n'),
    expected: 'lib/native_windows.py holds no REFUSAL this test can read',
  },
  'the refusal worded apart from the kernel scripts': {
    text: (text) => text.replace('because nobody could try it there', 'for now'),
    expected: "install does not name the kernel scripts' refusal, word for word",
  },
  'the 8.x install command left out': {
    text: (text) => text.replace('@8 install', '@latest install'),
    expected: 'install does not name the 8.x install command',
  },
  'the sentence on the 8.x install left out': {
    text: (text) => text.replace(UNCHANGED_SENTENCE, ''),
    expected: 'install does not name that an 8.x install already in this project was not changed',
  },
};

async function testNativeWindowsWaysOut() {
  console.log(`${colors.yellow}Test Suite: native Windows, the refusal's ways out${colors.reset}\n`);
  const pkg = await fs.readJson(path.join(REPO_ROOT, 'package.json'));
  const kernelFile = path.join(REPO_ROOT, 'skills', 'ultracode-goal', 'scripts', 'lib', 'native_windows.py');
  const kernelSource = (await fs.readFile(kernelFile, 'utf8')).replaceAll('\r\n', '\n');
  const kernel = kernelRefusal(kernelSource);
  const all = [];
  const printed = {};
  for (const command of ['install', 'update']) {
    const dir = await freshDir('nw-words');
    try {
      const run = await startCliAs('win32', [command], dir);
      const text = oneLine(run.stderr);
      printed[command] = text;
      const problems = waysOutProblems(command, text, pkg, kernel);
      all.push(...problems);
      assert(problems.length === 0, `${WAYS_OUT} [${command}]`, `${problems.join('; ')} stderr=${text.slice(0, 600)}`);
    } finally {
      await fs.remove(dir);
    }
  }
  assert(all.length === 0, WAYS_OUT, all.join('; '));
  for (const [what, seed] of Object.entries(WAYS_OUT_SEEDS)) {
    let changed = false;
    let problems;
    try {
      const seededPkg = seed.pkg ? seed.pkg(pkg) : pkg;
      const seededKernel = seed.kernel ? kernelRefusal(seed.kernel(kernelSource)) : kernel;
      const seededText = seed.text ? seed.text(printed.install) : printed.install;
      changed = seededPkg !== pkg || seededKernel !== kernel || seededText !== printed.install;
      problems = waysOutProblems('install', seededText, seededPkg, seededKernel);
    } catch (error) {
      // A check that throws on what it reads reports nothing: the case fails.
      problems = [`the check threw: ${error.message}`];
    }
    assert(
      changed && problems.some((problem) => problem.startsWith(seed.expected)),
      `${WAYS_OUT}, seeded: ${what}`,
      `changed: ${changed}; reported: ${problems.join('; ') || 'nothing'}`,
    );
  }
  console.log('');
}

/**
 * What is wrong with a run of a command that works on native Windows: an exit
 * status other than 0, an update notice, or a version check started.
 */
function workingProblems(label, run) {
  const problems = [];
  if (run.status !== 0) problems.push(`${label} exits ${run.status}, not 0`);
  if (oneLine(`${run.stdout} ${run.stderr}`).includes(UPDATE_NOTICE)) problems.push(`${label} prints an update notice`);
  if (run.requests.length > 0) problems.push(`${label} starts a version check (${run.requests.join(', ')})`);
  return problems;
}

/** Start the CLI with `args` in a new empty folder; the run and its problems as a command that works. */
async function workingCase(label, args, { cli = REAL_CLI, platform = 'win32' } = {}) {
  const dir = await freshDir('nw-works');
  try {
    const run = await startCliAs(platform, args, dir, cli);
    return { run, problems: workingProblems(label, run) };
  } finally {
    await fs.remove(dir);
  }
}

const WORKING_COMMANDS = { status: ['status'], uninstall: ['uninstall'], version: ['--version'], help: ['--help'] };

async function testNativeWindowsOthersWork() {
  console.log(`${colors.yellow}Test Suite: native Windows, the other commands work${colors.reset}\n`);
  const all = [];
  for (const [label, args] of Object.entries(WORKING_COMMANDS)) {
    const { problems } = await workingCase(label, args);
    all.push(...problems);
    assert(problems.length === 0, `${OTHERS_WORK} [${args.join(' ')}]`, problems.join('; '));
  }
  // The control: on Linux the same status, with the same answer served, starts
  // the check and prints the notice, so the cases above cannot pass for want of one.
  {
    const { run } = await workingCase('status', ['status'], { platform: 'linux' });
    const shown = run.status === 0 && oneLine(run.stderr).includes(UPDATE_NOTICE) && run.requests.length === 1;
    if (!shown) all.push('the served answer printed no notice on linux');
    assert(
      shown,
      `${OTHERS_WORK} [status on linux, the control: the served answer prints the notice]`,
      `status=${run.status} requests=${run.requests.join(', ')} stderr=${oneLine(run.stderr).slice(0, 200)}`,
    );
  }
  assert(all.length === 0, OTHERS_WORK, all.join('; '));

  const copy = await copyCli();
  try {
    const anchor = '  action: async () => {\n';
    const seeded = await mutateCopy(copy.root, 'commands/uninstall.js', (source) =>
      source.replace(
        anchor,
        `${anchor}    if (process.platform === 'win32') {\n      console.error('UltraCode-Goal: uninstall refused on native Windows.');\n      process.exit(1);\n    }\n`,
      ),
    );
    const { problems } = await workingCase('uninstall', ['uninstall'], { cli: copy.cli });
    assert(
      seeded && problems.includes('uninstall exits 1, not 0'),
      `${OTHERS_WORK}, seeded: uninstall refusing too`,
      `seeded: ${seeded}; reported: ${problems.join('; ') || 'nothing'}`,
    );
  } finally {
    await removeCliCopy(copy);
  }

  const started = await copyCli();
  try {
    const seeded = await mutateCopy(started.root, 'ucg-cli.js', (source) =>
      source.replace('nativeWindows.isNativeWindows() ? async () => {} : startVersionCheck(', 'startVersionCheck('),
    );
    const { problems } = await workingCase('status', ['status'], { cli: started.cli });
    const reported =
      problems.includes('status prints an update notice') &&
      problems.some((problem) => problem.startsWith('status starts a version check'));
    assert(
      seeded && reported,
      `${OTHERS_WORK}, seeded: the version check started on native Windows`,
      `seeded: ${seeded}; reported: ${problems.join('; ') || 'nothing'}`,
    );
  } finally {
    await removeCliCopy(started);
  }
  console.log('');
}

const HINTS = 'status and uninstall on native Windows name the ways out where they would name install or update';

/** The sentence of the kernel scripts' refusal (`kernel`) that names the ways out, or null. */
function waysOutSentence(kernel) {
  const match = kernel === null ? null : /Ways out: [\s\S]*?\.(?= To say )/.exec(kernel);
  return match ? oneLine(match[0]) : null;
}

/**
 * The runs whose output, elsewhere, tells the user to run `install` or
 * `update` (`hint`), each with the project folder it runs in.
 */
const HINT_CASES = {
  'status in an empty folder': { args: ['status'], folder: async () => {}, hint: 'install' },
  'status over an 8.x install whose module copy is out of sync': { args: ['status'], folder: writeInstall8x, hint: 'update' },
  'uninstall over a module folder with no manifest': {
    args: ['uninstall'],
    folder: async (dir) => fs.ensureDir(path.join(dir, '_bmad', 'ucg')),
    hint: 'install',
  },
};

/**
 * What is wrong with a run of a case of HINT_CASES on native Windows: an exit
 * status other than 0, output that does not hold the kernel scripts' ways out
 * (`waysOut`) word for word, or output that tells the user to run `install`
 * or `update`, the two commands that refuse there.
 */
function hintProblems(label, run, pkg, waysOut) {
  const problems = [];
  const text = oneLine(`${run.stdout} ${run.stderr}`);
  if (run.status !== 0) problems.push(`${label} exits ${run.status}, not 0`);
  if (waysOut === null) problems.push('lib/native_windows.py holds no ways out this test can read');
  else if (!text.includes(waysOut)) problems.push(`${label} does not name the ways out of the kernel scripts' refusal, word for word`);
  for (const command of ['install', 'update']) {
    if (text.includes(`npx ${pkg.name} ${command}`)) problems.push(`${label} tells the user to run ${command}, which refuses there`);
  }
  return problems;
}

/** Start a case of HINT_CASES in a new project folder of its kind; the run. */
async function hintRun({ args, folder }, { cli = REAL_CLI, platform = 'win32' } = {}) {
  const dir = await freshDir('nw-hints');
  try {
    await folder(dir);
    return await startCliAs(platform, args, dir, cli);
  } finally {
    await fs.remove(dir);
  }
}

/** Each seeded case: the case it runs, the file of a copy of tools/cli/ it changes, how, and the line it expects. */
const HINT_SEEDS = {
  'status naming install on native Windows': {
    case: 'status in an empty folder',
    file: 'commands/status.js',
    change: (source) => source.replaceAll('nativeWindows.isNativeWindows()', 'false'),
    expected: 'status in an empty folder tells the user to run install',
  },
  'status naming update on native Windows': {
    case: 'status over an 8.x install whose module copy is out of sync',
    file: 'commands/status.js',
    change: (source) => source.replaceAll('nativeWindows.isNativeWindows()', 'false'),
    expected: 'status over an 8.x install whose module copy is out of sync tells the user to run update',
  },
  'uninstall naming install on native Windows': {
    case: 'uninstall over a module folder with no manifest',
    file: 'commands/uninstall.js',
    change: (source) => source.replace('ucgExists && nativeWindows.isNativeWindows()', 'ucgExists && false'),
    expected: 'uninstall over a module folder with no manifest tells the user to run install',
  },
  'the ways out worded apart from the kernel scripts': {
    case: 'status in an empty folder',
    file: 'native-windows.js',
    change: (source) => source.replace('stay on the last 8.x release', 'stay on 8.x'),
    expected: "status in an empty folder does not name the ways out of the kernel scripts' refusal",
  },
};

async function testNativeWindowsHints() {
  console.log(`${colors.yellow}Test Suite: native Windows, the hints of status and uninstall${colors.reset}\n`);
  const pkg = await fs.readJson(path.join(REPO_ROOT, 'package.json'));
  const kernelFile = path.join(REPO_ROOT, 'skills', 'ultracode-goal', 'scripts', 'lib', 'native_windows.py');
  const waysOut = waysOutSentence(kernelRefusal((await fs.readFile(kernelFile, 'utf8')).replaceAll('\r\n', '\n')));
  const all = [];
  for (const [label, kase] of Object.entries(HINT_CASES)) {
    const run = await hintRun(kase);
    const problems = hintProblems(label, run, pkg, waysOut);
    all.push(...problems);
    assert(
      problems.length === 0,
      `${HINTS} [${label}]`,
      `${problems.join('; ')} output=${oneLine(`${run.stdout} ${run.stderr}`).slice(0, 400)}`,
    );
    // The control: on Linux the same run names the command, so the case reaches the hint the ways out replace.
    const control = await hintRun(kase, { platform: 'linux' });
    const named = oneLine(`${control.stdout} ${control.stderr}`).includes(`npx ${pkg.name} ${kase.hint}`);
    if (!named) all.push(`${label} on linux names no ${kase.hint}`);
    assert(
      named,
      `${HINTS} [${label} on linux, the control: it names ${kase.hint}]`,
      oneLine(`${control.stdout} ${control.stderr}`).slice(0, 400),
    );
  }
  assert(all.length === 0, HINTS, all.join('; '));
  for (const [what, seed] of Object.entries(HINT_SEEDS)) {
    const copy = await copyCli();
    try {
      const seeded = await mutateCopy(copy.root, seed.file, seed.change);
      const problems = hintProblems(seed.case, await hintRun(HINT_CASES[seed.case], { cli: copy.cli }), pkg, waysOut);
      assert(
        seeded && problems.some((problem) => problem.startsWith(seed.expected)),
        `${HINTS}, seeded: ${what}`,
        `seeded: ${seeded}; reported: ${problems.join('; ') || 'nothing'}`,
      );
    } finally {
      await removeCliCopy(copy);
    }
  }
  console.log('');
}

// The files that may hold the platform test of the installer's refusal.
const PLATFORM_TEST_FILES = new Set([
  'tools/cli/native-windows.js',
  'tools/cli/ucg-cli.js',
  'tools/cli/commands/install.js',
  'tools/cli/commands/update.js',
]);

// The files that may also load the refusal's module, to word their hints by it, and read no platform themselves.
const REFUSAL_WORDS_FILES = new Set(['tools/cli/commands/status.js', 'tools/cli/commands/uninstall.js']);

/** Every JavaScript file of the installer under `root` (tools/cli/ and the npx entry), with forward slashes. */
function installerSources(root) {
  const files = [];
  const walk = (relative) => {
    for (const entry of fs.readdirSync(path.join(root, ...relative.split('/')), { withFileTypes: true })) {
      const child = `${relative}/${entry.name}`;
      if (entry.isDirectory()) walk(child);
      else if (/\.[cm]?js$/.test(entry.name)) files.push(child);
    }
  };
  walk('tools/cli');
  if (fs.existsSync(path.join(root, 'tools', 'ucg-npx-wrapper.js'))) files.push('tools/ucg-npx-wrapper.js');
  return files.toSorted();
}

const PLATFORM_VALUE = /(['"`])(win32|win64|win|windows|windows_nt|cygwin|msys|mingw32|mingw64)\1/gi;
const PLATFORM_ENV_KEY = /platform|windows|win32|wsl|msystem|ostype|^os$/i;

/**
 * Each way a file of the installer can read the platform, with what it finds
 * in `code`: `allowed` tells whether the file is one that may hold the
 * platform test, the only files that may read process.platform or load the
 * refusal's module; a file of REFUSAL_WORDS_FILES (`file`) may load the module
 * too. A platform's value, in any file, must be compared there with
 * process.platform itself.
 */
const PLATFORM_READ_RULES = [
  (code, allowed) =>
    !allowed && /\bprocess\s*(?:\?\.\s*|\.\s*)platform\b|\bprocess\s*(?:\?\.\s*)?\[\s*['"`]platform['"`]\s*\]/.test(code)
      ? ['reads process.platform']
      : [],
  (code, allowed, file) =>
    !allowed && !REFUSAL_WORDS_FILES.has(file) && /require\(\s*['"`][^'"`]*native-windows(?:\.js)?['"`]\s*\)/.test(code)
      ? ["loads the refusal's module"]
      : [],
  (code) =>
    /(?:[=:(,]|\breturn)\s*(?:(?:globalThis|global)\s*\.\s*)?process\s*(?=[;,)}\]\n]|$)|require\(\s*['"`](?:node:)?process['"`]\s*\)|\[\s*['"`]process['"`]\s*\]/m.test(
      code,
    )
      ? ['binds process to another name, where its platform is read unseen']
      : [],
  (code) =>
    /require\(\s*['"`](?:node:)?os['"`]\s*\)\s*(?:\?\.\s*|\.\s*)(?:platform|type|release|version|machine)\b|\.\s*(?:platform|type)\s*\(\s*\)|\{[^}]*\b(?:platform|type|release|version|machine)\b[^}]*\}\s*=\s*require\(\s*['"`](?:node:)?os['"`]\s*\)|(?:\bfrom\s+|\bimport\s*\(\s*)['"`](?:node:)?os['"`]/.test(
      code,
    )
      ? ["reads the platform through Node's os module"]
      : [],
  (code) => {
    const keys = [];
    for (const match of code.matchAll(/\bprocess\s*(?:\?\.|\.)\s*env\s*(?:(?:\?\.|\.)\s*([A-Za-z_$][\w$]*)|(?:\?\.)?\[\s*([^\]]*)\])/g)) {
      const literal = match[2] === undefined ? match[1] : /^(['"`])([^'"`]*)\1$/.exec(match[2].trim())?.[2];
      keys.push(literal === undefined ? null : literal);
    }
    // process.env taken whole (bound to a name, destructured or handed on), where any key is read unseen.
    const whole = /\bprocess\s*(?:\?\.|\.)\s*env\b(?!\s*(?:\?\.|\.|\[))/.test(code);
    return whole || keys.some((key) => key === null || PLATFORM_ENV_KEY.test(key))
      ? ['reads the platform from an environment variable']
      : [];
  },
  (code) => (/['"`][^'"`\n]*--(?:platform|os|windows|win32|native-windows)\b/i.test(code) ? ['takes the platform from a flag'] : []),
  (code) => (/['"`][^'"`\n]*\/proc\/(?:version|sys\/kernel\/osrelease)/.test(code) ? ['reads the platform from a file'] : []),
  (code) => {
    const found = [];
    for (const match of code.matchAll(PLATFORM_VALUE)) {
      const before = code.slice(0, match.index);
      const after = code.slice(match.index + match[0].length);
      const direct = /\bprocess\s*\.\s*platform\s*[!=]==?\s*$/.test(before) || /^\s*[!=]==?\s*process\s*\.\s*platform\b/.test(after);
      if (!direct) found.push(`compares a platform it did not read from process.platform with ${match[0]}`);
    }
    return found;
  },
];

/** One line per way a file of the installer under `root` reads or tests the platform outside the refusal's place. */
function platformRefusalProblems(root) {
  const problems = [];
  for (const file of installerSources(root)) {
    const code = fs.readFileSync(path.join(root, ...file.split('/')), 'utf8');
    for (const rule of PLATFORM_READ_RULES) {
      for (const finding of rule(code, PLATFORM_TEST_FILES.has(file), file)) problems.push(`${file} ${finding}`);
    }
  }
  return problems;
}

/** Each seeded case: the file of a copy of tools/cli/ it changes, how, and the line the scan must report. */
const NO_LIBRARY_REFUSAL_SEEDS = {
  'a refusal in installer.js': {
    file: 'lib/installer.js',
    change: (source) =>
      `if (process.platform === 'win32') {\n  console.error('UltraCode-Goal: refused on native Windows.');\n  process.exit(1);\n}\n${source}`,
    expected: 'tools/cli/lib/installer.js reads process.platform',
  },
  'a platform read from an environment variable': {
    file: 'commands/install.js',
    change: (source) => `const runsOn = process.env.UCG_PLATFORM || 'linux';\n${source}`,
    expected: 'tools/cli/commands/install.js reads the platform from an environment variable',
  },
  'process aliased in installer.js': {
    file: 'lib/installer.js',
    change: (source) => `const { platform } = process;\n${source}`,
    expected: 'tools/cli/lib/installer.js binds process to another name',
  },
  'os.platform() in the uninstall command': {
    file: 'commands/uninstall.js',
    change: (source) => `const os = require('node:os');\nconst onWindows = os.platform().startsWith('win');\n${source}`,
    expected: "tools/cli/commands/uninstall.js reads the platform through Node's os module",
  },
  "require('os').platform in a library file": {
    file: 'lib/manifest.js',
    change: (source) => `const runsOn = require('os').platform;\n${source}`,
    expected: "tools/cli/lib/manifest.js reads the platform through Node's os module",
  },
  'the refusal loaded by installer.js': {
    file: 'lib/installer.js',
    change: (source) => `const nativeWindows = require('../native-windows');\n${source}`,
    expected: "tools/cli/lib/installer.js loads the refusal's module",
  },
  'a platform flag on the install command': {
    file: 'commands/install.js',
    change: (source) => source.replace('  options: [],\n', "  options: [['--platform <name>', 'the platform to install for']],\n"),
    expected: 'tools/cli/commands/install.js takes the platform from a flag',
  },
  'a platform read from a file in the update command': {
    file: 'commands/update.js',
    change: (source) => `const runsOn = require('node:fs').readFileSync('.platform', 'utf8').trim() === 'win32';\n${source}`,
    expected: "tools/cli/commands/update.js compares a platform it did not read from process.platform with 'win32'",
  },
  'a release file read in the update command': {
    file: 'commands/update.js',
    change: (source) => `const runsOnWsl = require('node:fs').readFileSync('/proc/version', 'utf8').includes('microsoft');\n${source}`,
    expected: 'tools/cli/commands/update.js reads the platform from a file',
  },
  'a platform test in the status command': {
    file: 'commands/status.js',
    change: (source) => `if (process.platform === 'win32') process.exit(1);\n${source}`,
    expected: 'tools/cli/commands/status.js reads process.platform',
  },
  'a platform test in the uninstall command, which may load the refusal': {
    file: 'commands/uninstall.js',
    change: (source) => `if (process.platform === 'win32') process.exit(1);\n${source}`,
    expected: 'tools/cli/commands/uninstall.js reads process.platform',
  },
  'the platform read by its key in the status command': {
    file: 'commands/status.js',
    change: (source) => `const runsOn = process['platform'];\n${source}`,
    expected: 'tools/cli/commands/status.js reads process.platform',
  },
  'process loaded as a module in a library file': {
    file: 'lib/ui.js',
    change: (source) => `const proc = require('node:process');\n${source}`,
    expected: 'tools/cli/lib/ui.js binds process to another name',
  },
  'the platform destructured from the os module in installer.js': {
    file: 'lib/installer.js',
    change: (source) => `const { platform } = require('node:os');\n${source}`,
    expected: "tools/cli/lib/installer.js reads the platform through Node's os module",
  },
  'the environment destructured in the update command': {
    file: 'commands/update.js',
    change: (source) => `const { UCG_PLATFORM } = process.env;\n${source}`,
    expected: 'tools/cli/commands/update.js reads the platform from an environment variable',
  },
  'an environment variable named at run time in installer.js': {
    file: 'lib/installer.js',
    change: (source) => `const key = 'UCG_PLATFORM';\nconst runsOn = process.env[key];\n${source}`,
    expected: 'tools/cli/lib/installer.js reads the platform from an environment variable',
  },
  'the environment bound to a name in the install command': {
    file: 'commands/install.js',
    change: (source) => `const env = process.env;\n${source}`,
    expected: 'tools/cli/commands/install.js reads the platform from an environment variable',
  },
  'process read by its key from the global object in a library file': {
    file: 'lib/ui.js',
    change: (source) => `const runsOn = globalThis['process'].platform;\n${source}`,
    expected: 'tools/cli/lib/ui.js binds process to another name',
  },
  'the os module imported in the status command': {
    file: 'commands/status.js',
    change: (source) => `import os from 'node:os';\n${source}`,
    expected: "tools/cli/commands/status.js reads the platform through Node's os module",
  },
  'the os module imported at run time in the status command': {
    file: 'commands/status.js',
    change: (source) => `const runsOn = import('node:os').then((os) => os.platform);\n${source}`,
    expected: "tools/cli/commands/status.js reads the platform through Node's os module",
  },
};

async function testInstallerLibraryHoldsNoPlatformRefusal() {
  console.log(`${colors.yellow}Test Suite: native Windows, where the installer tests the platform${colors.reset}\n`);
  const problems = platformRefusalProblems(REPO_ROOT);
  assert(problems.length === 0, NO_LIBRARY_REFUSAL, problems.join('; '));
  for (const [what, seed] of Object.entries(NO_LIBRARY_REFUSAL_SEEDS)) {
    const root = await freshDir('nw-scan');
    try {
      await fs.copy(path.join(REPO_ROOT, 'tools', 'cli'), path.join(root, 'tools', 'cli'));
      await fs.copy(path.join(REPO_ROOT, 'tools', 'ucg-npx-wrapper.js'), path.join(root, 'tools', 'ucg-npx-wrapper.js'));
      const changed = await mutateCopy(root, seed.file, seed.change);
      const found = platformRefusalProblems(root);
      assert(
        changed && found.some((problem) => problem.startsWith(seed.expected)),
        `${NO_LIBRARY_REFUSAL}, seeded: ${what}`,
        `changed: ${changed}; reported: ${found.join('; ') || 'nothing'}`,
      );
    } finally {
      await fs.remove(root);
    }
  }
  console.log('');
}

// ============================================================
// Runner
// ============================================================

/**
 * Banner geometry: the installer box must render with a single, consistent
 * right edge, the horizontal rules must match the box's outer width, and the
 * box must fit the terminal at every width (regression: the tagline row used
 * to overflow the frame because over-long content padded to zero silently).
 */
async function testBannerGeometry() {
  console.log(`\n${colors.cyan}Banner geometry...${colors.reset}`);
  // eslint-disable-next-line no-control-regex -- stripping ANSI escape codes for width checks
  const strip = (s) => s.replaceAll(/\u001B\[\d+(?:;\d+)*m/g, '');
  const uiPath = require.resolve('../tools/cli/lib/ui.js');

  for (const cols of [80, 100, 60, 40]) {
    delete require.cache[uiPath];
    const originalColumns = process.stdout.columns;
    const originalLog = console.log;
    const originalWrite = process.stdout.write;
    const lines = [];
    process.stdout.columns = cols;
    console.log = (...args) => lines.push(args.join(' '));
    process.stdout.write = () => true; // swallow the clack intro frame
    try {
      const { UI } = require(uiPath);
      new UI().displayBanner();
    } finally {
      console.log = originalLog;
      process.stdout.write = originalWrite;
      process.stdout.columns = originalColumns;
    }

    const plain = lines.map(strip);
    const boxLines = plain.filter((l) => /[╔╟╚║╝]/.test(l));
    const edges = new Set(boxLines.map((l) => l.trimEnd().length));
    const edge = [...edges][0];
    const rules = plain.filter((l) => /━/.test(l));

    assert(edges.size === 1, `banner box has one consistent right edge at ${cols} cols`, `edges: ${[...edges].join(', ')}`);
    assert(edge <= cols, `banner box fits a ${cols}-col terminal`, `edge ${edge} > ${cols}`);
    assert(
      rules.every((l) => l.trimEnd().length === edge),
      `horizontal rules match the box width at ${cols} cols`,
    );
  }
}

async function runTests() {
  console.log(`${colors.cyan}========================================`);
  console.log('UCG CLI Integration Tests');
  console.log(`========================================${colors.reset}\n`);

  await testFreshInstall();
  await testUpdatePreservesConfig();
  await testHelpCatalogRegistration();
  await testUninstallCleansUp();
  await testIdeSkillInstallation();
  await testManifestAccuracy();
  await testFreshInstallWithoutLearning();
  await testGitignoreEntries();
  await testStep6bUcgAwareness();
  await testStep6bDeclineNoOp();
  await testReinstallAntiZombie();
  await testSkillParityDetection();
  await testStatusCoversEverySkill();
  await testBannerGeometry();
  await testNativeWindowsRefusal();
  await testNativeWindowsTwin();
  await testNativeWindowsWaysOut();
  await testNativeWindowsOthersWork();
  await testNativeWindowsHints();
  await testInstallerLibraryHoldsNoPlatformRefusal();

  console.log(`${colors.cyan}========================================`);
  console.log('Test Results:');
  console.log(`  Passed: ${colors.green}${passed}${colors.reset}`);
  console.log(`  Failed: ${colors.red}${failed}${colors.reset}`);
  console.log(`========================================${colors.reset}\n`);

  if (failed === 0) {
    console.log(`${colors.green}All CLI integration tests passed!${colors.reset}\n`);
    process.exit(0);
  } else {
    console.log(`${colors.red}Some CLI integration tests failed${colors.reset}\n`);
    process.exit(1);
  }
}

runTests().catch((error) => {
  console.error(`${colors.red}Test runner failed:${colors.reset}`, error.message);
  console.error(error.stack);
  process.exit(1);
});
