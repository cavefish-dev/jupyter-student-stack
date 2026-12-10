// A "PowerShell" item next to "Terminal" in the launcher (and in the command palette).
//
// JupyterLab's terminals all run the server's default shell (bash). The server's
// REST API accepts a `shell_command` for one new terminal, so we ask for pwsh
// there and then open that terminal like any other.
import { JupyterFrontEnd, JupyterFrontEndPlugin } from '@jupyterlab/application';
import { ICommandPalette } from '@jupyterlab/apputils';
import { URLExt } from '@jupyterlab/coreutils';
import { ILauncher } from '@jupyterlab/launcher';
import { ServerConnection } from '@jupyterlab/services';
import { LabIcon } from '@jupyterlab/ui-components';

const COMMAND = 'jss-powershell-terminal:open';
const SHELL = ['pwsh', '-NoLogo'];

const powershellIcon = new LabIcon({
  name: 'jss-powershell-terminal:icon',
  svgstr: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
  <rect x="1" y="3" width="22" height="18" rx="2.5" fill="#2b5797"/>
  <path d="M5.5 8.5 10 12l-4.5 3.5" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
  <path d="M12 16h6" stroke="#fff" stroke-width="2" stroke-linecap="round"/>
</svg>`
});

const plugin: JupyterFrontEndPlugin<void> = {
  id: 'jss-powershell-terminal:plugin',
  description: 'Adds a PowerShell terminal to the launcher.',
  autoStart: true,
  optional: [ILauncher, ICommandPalette],
  activate: (
    app: JupyterFrontEnd,
    launcher: ILauncher | null,
    palette: ICommandPalette | null
  ) => {
    if (!app.serviceManager.terminals.isAvailable()) {
      return;
    }

    app.commands.addCommand(COMMAND, {
      label: args => (args['isLauncher'] ? 'PowerShell' : 'New PowerShell Terminal'),
      caption: 'Start a new PowerShell terminal',
      icon: args => (args['isPalette'] ? undefined : powershellIcon),
      execute: async args => {
        const settings = app.serviceManager.serverSettings;
        const body: { shell_command: string[]; cwd?: string } = { shell_command: SHELL };
        if (typeof args['cwd'] === 'string' && args['cwd']) {
          body.cwd = args['cwd']; // the launcher's folder, as for the normal terminal
        }
        const response = await ServerConnection.makeRequest(
          URLExt.join(settings.baseUrl, 'api', 'terminals'),
          { method: 'POST', body: JSON.stringify(body) },
          settings
        );
        if (!response.ok) {
          throw await ServerConnection.ResponseError.create(response);
        }
        const { name } = (await response.json()) as { name: string };
        // The tab's title comes from PowerShell itself (docker/install/powershell-profile.ps1).
        return app.commands.execute('terminal:open', { name });
      }
    });

    launcher?.add({ command: COMMAND, category: 'Other', rank: 1, args: { isLauncher: true } });
    palette?.addItem({ command: COMMAND, category: 'Terminal', args: { isPalette: true } });
  }
};

export default plugin;
