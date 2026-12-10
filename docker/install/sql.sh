#!/bin/bash
# SQL: xeus-sqlite kernel + SQL language server
# (docker/lsp/sql-language-server, mounted at /tmp/sql-language-server)
set -euxo pipefail

mamba install -y -c conda-forge xeus-sqlite
mamba clean -afy

lsp_dir=/opt/sql-language-server
cp -r /tmp/sql-language-server "${lsp_dir}"
npm install --prefix "${lsp_dir}" --omit=dev --no-audit --no-fund
cp "${lsp_dir}/jupyter-lsp.json" "${CONDA_DIR}/etc/jupyter/jupyter_server_config.d/sql-language-server.json"
npm cache clean --force
