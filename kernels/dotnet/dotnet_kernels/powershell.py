"""PowerShell kernel: every cell runs in one pwsh session (see host.ps1)."""

import os

from . import __version__
from .hostkernel import HostDied, HostKernel

HOST_SCRIPT = os.path.join(os.path.dirname(__file__), "host.ps1")


class PowerShellKernel(HostKernel):
    implementation = "powershell_kernel"
    implementation_version = __version__
    language = "powershell"
    language_version = "7"
    language_info = {
        "name": "powershell",
        "mimetype": "text/x-powershell",
        "file_extension": ".ps1",
        "codemirror_mode": "powershell",
        "pygments_lexer": "powershell",
    }
    banner = "PowerShell - one session shared by every cell"
    help_links = [{"text": "PowerShell documentation",
                   "url": "https://learn.microsoft.com/powershell/scripting/overview"}]
    session_name = "PowerShell"

    def host_command(self):
        return [os.environ.get("JSS_PWSH", "pwsh"), "-NoLogo", "-NoProfile",
                "-NonInteractive", "-File", HOST_SCRIPT]

    def do_complete(self, code, cursor_pos):
        matches, start, end = [], cursor_pos, cursor_pos
        try:
            self._send({"op": "complete", "code": code, "cursor": cursor_pos})
            reply = self._wait(silent=True)
            matches, start, end = reply["matches"], reply["start"], reply["end"]
        except (HostDied, KeyError):
            pass  # the next execute restarts the session and explains why
        return {"status": "ok", "matches": matches, "cursor_start": start,
                "cursor_end": end, "metadata": {}}


if __name__ == "__main__":
    from ipykernel.kernelapp import IPKernelApp

    IPKernelApp.launch_instance(kernel_class=PowerShellKernel)
