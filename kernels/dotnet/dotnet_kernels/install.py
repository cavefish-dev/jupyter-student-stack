"""Install the kernelspecs: python -m dotnet_kernels.install [--user | --sys-prefix | --prefix DIR]"""

import argparse
import json
import os
import sys
import tempfile

from jupyter_client.kernelspec import KernelSpecManager

KERNELS = {
    "csharp": {
        "argv": [sys.executable, "-m", "dotnet_kernels.csharp", "-f", "{connection_file}"],
        "display_name": "C#",
        "language": "csharp",
    },
    "powershell": {
        "argv": [sys.executable, "-m", "dotnet_kernels.powershell", "-f", "{connection_file}"],
        "display_name": "PowerShell",
        "language": "powershell",
    },
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--user", action="store_true", help="install for the current user")
    group.add_argument("--sys-prefix", action="store_true", help="install into sys.prefix")
    group.add_argument("--prefix", help="install into this prefix")
    args = parser.parse_args(argv)

    prefix = sys.prefix if args.sys_prefix else args.prefix
    for name, spec in KERNELS.items():
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "kernel.json"), "w") as f:
                json.dump(spec, f, indent=2)
            dest = KernelSpecManager().install_kernel_spec(
                tmp, name, user=args.user, prefix=prefix, replace=True
            )
        print(f"Installed {spec['display_name']} kernel in {dest}")


if __name__ == "__main__":
    main()
