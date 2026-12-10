"""PowerShell language server for jupyterlab-lsp (registered as a jupyter_lsp_spec_v1 entry point).

PowerShell Editor Services is the server behind VS Code's PowerShell extension:
completion, hover, signature help, and PSScriptAnalyzer warnings.
docker/install/dotnet.sh installs it in /opt/powershell-editor-services.
"""

import os
import tempfile

PSES_DIR = os.environ.get("JSS_PSES_DIR", "/opt/powershell-editor-services")


def powershell_editor_services(manager):
    start = os.path.join(PSES_DIR, "PowerShellEditorServices", "Start-EditorServices.ps1")
    if not os.path.exists(start):
        return {}
    logs = os.path.join(tempfile.gettempdir(), f"powershell-editor-services-{os.getuid()}")
    command = (
        f"& '{start}' -HostName Jupyter -HostProfileId Jupyter -HostVersion 1.0.0"
        f" -BundledModulesPath '{PSES_DIR}' -LogPath '{logs}'"
        f" -SessionDetailsPath '{logs}/session.json' -LogLevel Warning"
        " -Stdio -LanguageServiceOnly"
    )
    return {
        "powershell-editor-services": {
            "version": 2,
            "display_name": "PowerShell Editor Services",
            "argv": [os.environ.get("JSS_PWSH", "pwsh"), "-NoLogo", "-NoProfile",
                     "-NonInteractive", "-Command", command],
            "languages": ["powershell"],
            "mime_types": ["text/x-powershell"],
            "urls": {"home": "https://github.com/PowerShell/PowerShellEditorServices"},
        }
    }
