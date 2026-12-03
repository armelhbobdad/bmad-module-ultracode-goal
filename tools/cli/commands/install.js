const chalk = require('chalk');
const { Installer } = require('../lib/installer');
const { UI } = require('../lib/ui');
const nativeWindows = require('../native-windows');

module.exports = {
  command: 'install',
  description: 'Install UltraCode Goal into your project',
  options: [],
  action: async () => {
    // UCG 9.0.0 does not run on native Windows yet: refuse there before the
    // first prompt and before anything in the project is read or written.
    if (nativeWindows.isNativeWindows()) nativeWindows.refuse();
    try {
      const ui = new UI();
      const config = await ui.promptInstall();

      if (config.cancelled) {
        console.log(chalk.yellow('\nInstallation cancelled.'));
        process.exit(0);
        return;
      }

      const installer = new Installer();
      const result = await installer.install(config);

      if (result && result.success) {
        ui.displaySuccess(config.ucgFolder, config.ides, config._action);
        process.exit(0);
      } else {
        console.error(chalk.red('\nInstallation failed.'));
        process.exit(1);
      }
    } catch (error) {
      console.error(chalk.red('\nInstallation failed:'), error.message);
      console.error(chalk.dim(error.stack));
      process.exit(1);
    }
  },
};
