# SQL language server

[sql-language-server](https://github.com/joe-re/sql-language-server) 1.7.1 (its
last release, November 2024) installed with npm `overrides` in `package.json`:

- `vscode-languageserver-protocol` 3.17.0-next.14: the version its
  `vscode-languageserver` 8.0.0-next.8 was built for. With the current 3.18
  the server stops at start-up (`ERR_PACKAGE_PATH_NOT_EXPORTED`).
- `jest`: an empty stand-in (`stubs/jest`). It's listed as a dependency but
  never loaded, and pulled in old packages with known vulnerabilities.
- `mysql2`, `ssh2`, `node-gyp`, `tar`: current versions instead of the
  vulnerable ones it asks for (MySQL connections, SSH tunnels, and building
  `sqlite3` from source, which the prebuilt binary makes unnecessary).

`docker/install/sql.sh` installs it in `/opt/sql-language-server` and
registers it with jupyter-lsp (`jupyter-lsp.json`).
