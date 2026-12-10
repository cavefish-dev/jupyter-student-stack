"""Check an image's JupyterLab extras from inside it (run by ci/test-image-extras.sh).

- jupyter-lsp finds the language servers the image should have, and each one
  answers an LSP `initialize` (Markdown, PowerShell and SQL also report a warning).
- In images with PowerShell: the launcher extension is installed, and the
  terminals API still starts a terminal with the shell we ask for (the
  extension relies on that).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

from jupyter_lsp import LanguageServerManager

failures = []


def check(ok, message):
    print(("ok    " if ok else "FAIL  ") + message)
    if not ok:
        failures.append(message)


def lsp_session(argv, root, language, text, timeout=60):
    """Initialize a stdio language server, open `text`, return (capabilities, diagnostics)."""
    proc = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, cwd=root)

    def send(message):
        body = json.dumps(message).encode()
        proc.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
        proc.stdin.flush()

    def receive():
        length = None
        while True:
            line = proc.stdout.readline()
            if not line:
                raise EOFError("the server exited")
            line = line.strip()
            if not line:
                break
            name, _, value = line.decode().partition(":")
            if name.lower() == "content-length":
                length = int(value)
        return json.loads(proc.stdout.read(length))

    uri = f"file://{root}/check.{ {'markdown': 'md', 'powershell': 'ps1'}.get(language, language) }"
    deadline = time.time() + timeout
    capabilities, diagnostics = None, []
    try:
        send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
              "params": {"processId": None, "rootUri": f"file://{root}", "capabilities": {}}})
        while time.time() < deadline:
            message = receive()
            if "id" in message and "method" in message:  # a request from the server
                items = message.get("params", {}).get("items", [])
                send({"jsonrpc": "2.0", "id": message["id"],
                      "result": [{}] * len(items) if message["method"] == "workspace/configuration" else None})
            elif message.get("id") == 1:
                capabilities = message["result"]["capabilities"]
                send({"jsonrpc": "2.0", "method": "initialized", "params": {}})
                send({"jsonrpc": "2.0", "method": "textDocument/didOpen", "params": {"textDocument": {
                    "uri": uri, "languageId": language, "version": 1, "text": text}}})
            elif message.get("method") == "textDocument/publishDiagnostics" and message["params"]["diagnostics"]:
                diagnostics = message["params"]["diagnostics"]
                break
    finally:
        proc.kill()
    return capabilities, diagnostics


def check_language_servers():
    manager = LanguageServerManager()
    manager.init_language_servers()
    servers = manager.language_servers
    expected = ["pylsp", "bash-language-server", "jss-markdown-language-server"]
    if shutil.which("pwsh"):
        expected.append("powershell-editor-services")
    if os.path.exists("/opt/sql-language-server"):
        expected.append("sql-language-server")
    for key in expected:
        argv = servers.get(key, {}).get("argv")
        check(bool(argv) and shutil.which(argv[0]) is not None, f"language server {key} is configured")

    root = tempfile.mkdtemp()
    samples = {
        # an undefined reference: remark-lint's recommended rules warn about it
        "jss-markdown-language-server": ("markdown", "# Title\n\nSee [the docs][nope].\n", "remark-lint"),
        # an alias: PSScriptAnalyzer warns about it
        "powershell-editor-services": ("powershell", "gci /tmp\n", "PSScriptAnalyzer"),
        # a typo in a keyword: the SQL parser reports it
        "sql-language-server": ("sql", "SELECT * FROM users WHER id = 1;\n", "sql"),
    }
    for key, (language, text, source) in samples.items():
        if key not in expected or key not in servers:
            continue
        try:
            capabilities, diagnostics = lsp_session(servers[key]["argv"], root, language, text)
        except Exception as e:  # noqa: BLE001 - report and carry on
            capabilities, diagnostics = None, []
            print(f"      {key}: {e}")
        check(capabilities is not None, f"{key} answers initialize")
        check(any(d.get("source") == source for d in diagnostics), f"{key} reports {source} warnings")


def check_powershell_terminal():
    listing = subprocess.run(["jupyter", "labextension", "list"], capture_output=True, text=True)
    check("jss-powershell-terminal" in listing.stdout + listing.stderr,
          "the PowerShell launcher extension is installed")

    port, token = "8899", "image-extras"
    server = subprocess.Popen(["jupyter", "server", f"--port={port}", f"--IdentityProvider.token={token}",
                               "--ServerApp.open_browser=False"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}/api"

    def call(method, path, body=None):
        request = urllib.request.Request(base + path, method=method,
                                         data=json.dumps(body).encode() if body is not None else None,
                                         headers={"Authorization": f"token {token}"})
        with urllib.request.urlopen(request, timeout=10) as response:
            return json.loads(response.read() or b"null")

    try:
        for _ in range(60):
            try:
                call("GET", "/status")
                break
            except OSError:
                time.sleep(1)
        name = call("POST", "/terminals", {"shell_command": ["pwsh", "-NoLogo"]})["name"]
        time.sleep(3)
        shells = subprocess.run(["ps", "-o", "comm=", "--ppid", str(server.pid)],
                                capture_output=True, text=True).stdout.split()
        check("pwsh" in shells, f"the terminals API starts the requested shell (children: {shells})")
        call("DELETE", f"/terminals/{name}")
    finally:
        server.terminate()
        server.wait()


check_language_servers()
if shutil.which("pwsh"):
    check_powershell_terminal()
if failures:
    sys.exit(f"{len(failures)} check(s) failed")
