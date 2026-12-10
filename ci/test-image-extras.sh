#!/bin/bash
# Check an image's JupyterLab extras: language servers and the PowerShell terminal.
# Usage: ci/test-image-extras.sh <image>
set -euo pipefail
image="${1:?usage: $0 <image>}"

docker run --rm -i --entrypoint python "${image}" -u - < "$(dirname "$0")/check-image-extras.py"
