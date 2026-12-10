"""C# kernel: every cell runs in one Roslyn scripting session (see csharp-host/)."""

import os

from . import __version__
from .hostkernel import HostKernel

DEFAULT_HOST = "/opt/csharp-host/CSharpHost.dll"


class CSharpKernel(HostKernel):
    implementation = "csharp_kernel"
    implementation_version = __version__
    language = "csharp"
    language_version = "14"
    language_info = {
        "name": "csharp",
        "mimetype": "text/x-csharp",
        "file_extension": ".cs",
        "codemirror_mode": "text/x-csharp",
        "pygments_lexer": "csharp",
    }
    banner = "C# - one scripting session shared by every cell"
    help_links = [{"text": "C# documentation", "url": "https://learn.microsoft.com/dotnet/csharp/"}]
    session_name = "C#"

    def host_command(self):
        return [os.environ.get("JSS_DOTNET", "dotnet"),
                os.environ.get("JSS_CSHARP_HOST", DEFAULT_HOST)]


if __name__ == "__main__":
    from ipykernel.kernelapp import IPKernelApp

    IPKernelApp.launch_instance(kernel_class=CSharpKernel)
