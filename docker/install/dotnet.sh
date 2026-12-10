#!/bin/bash
# C# and PowerShell: this repo's kernels (source mounted at /tmp/dotnet-kernels).
# The .NET runtime and the C# kernel's host app are copied from the
# `dotnet-runtime` and `csharp-host` build stages; PowerShell comes from its release.
set -euxo pipefail
PWSH_VERSION=7.6.11 # LTS
PSES_VERSION=4.7.0 # PowerShell Editor Services (language server)

case "$(uname -m)" in
    x86_64) arch=x64 ;;
    aarch64) arch=arm64 ;;
    *) echo "Unsupported architecture: $(uname -m)" >&2; exit 1 ;;
esac

ln -s /opt/dotnet/dotnet /usr/local/bin/dotnet
dotnet --list-runtimes

pwsh_dir=/opt/microsoft/powershell/7
mkdir -p "${pwsh_dir}"
wget -q -O /tmp/pwsh.tar.gz \
    "https://github.com/PowerShell/PowerShell/releases/download/v${PWSH_VERSION}/powershell-${PWSH_VERSION}-linux-${arch}.tar.gz"
tar -xzf /tmp/pwsh.tar.gz -C "${pwsh_dir}"
rm /tmp/pwsh.tar.gz
chmod +x "${pwsh_dir}/pwsh"
ln -s "${pwsh_dir}/pwsh" /usr/local/bin/pwsh
pwsh -NoLogo -NoProfile -Command '$PSVersionTable.PSVersion.ToString()'

# Colours that read well on JupyterLab's light terminal too (see the file).
cp /tmp/install/powershell-profile.ps1 "${pwsh_dir}/profile.ps1"

# Language server for jupyterlab-lsp (registered by dotnet_kernels/lsp.py). Without
# PSScriptAnalyzer's compatibility profiles (~280 MB, only for opt-in rules) and the
# Windows PowerShell 5.1 binaries it's ~20 MB.
pses_dir=/opt/powershell-editor-services
wget -q -O /tmp/pses.zip \
    "https://github.com/PowerShell/PowerShellEditorServices/releases/download/v${PSES_VERSION}/PowerShellEditorServices.zip"
unzip -q /tmp/pses.zip -d "${pses_dir}"
rm -rf /tmp/pses.zip "${pses_dir}"/PSScriptAnalyzer/*/compatibility_profiles \
    "${pses_dir}/PowerShellEditorServices/bin/Desktop" "${pses_dir}/docs"

pip install --no-cache-dir /tmp/dotnet-kernels
python -m dotnet_kernels.install --sys-prefix
