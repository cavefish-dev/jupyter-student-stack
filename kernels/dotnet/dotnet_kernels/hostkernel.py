"""A Jupyter kernel that runs every cell in one long-lived host process.

The host (pwsh running host.ps1, or the C# host app) keeps the session state
between cells. Kernel and host talk over two pipes, one JSON object per line;
the host finds them in the JSS_REQUEST_FD and JSS_REPLY_FD environment variables.

  kernel -> host  {"op": "execute", "code": ...}
                  {"op": "complete", "code": ..., "cursor": n}
                  {"op": "input_reply", "value": "text" | null}
  host -> kernel  {"op": "done", "status": "ok" | "error", "result": ...,
                   "ename": ..., "evalue": ..., "traceback": [...]}
                  {"op": "completions", "matches": [...], "start": n, "end": n}
                  {"op": "input_request", "prompt": ..., "password": bool}

The cells' own output goes to the host's stdout/stderr and is streamed to the
notebook as it arrives. Reading the console (Read-Host, Console.ReadLine) asks
the notebook through input_request; with no one to answer it reads end-of-file.
"""

import codecs
import json
import os
import selectors
import signal
import subprocess

from ipykernel.kernelbase import Kernel


class HostDied(Exception):
    """The host process exited (e.g. `exit` in a cell)."""


class HostKernel(Kernel):
    #: Name shown to students in messages, e.g. "PowerShell".
    session_name = "session"

    def host_command(self):
        """The command that starts the host process."""
        raise NotImplementedError

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.host = None
        self._start_host()

    # ------------------------------------------------------------------ host

    def _start_host(self):
        request_read, request_write = os.pipe()
        reply_read, reply_write = os.pipe()
        env = dict(os.environ, JSS_REQUEST_FD=str(request_read), JSS_REPLY_FD=str(reply_write))
        self.host = subprocess.Popen(
            self.host_command(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            pass_fds=(request_read, reply_write),
            env=env,
            # Own process group: an interrupt reaches only the kernel, which then
            # stops the host and everything it started (see _restart_host).
            start_new_session=True,
        )
        os.close(request_read)
        os.close(reply_write)
        self._requests = os.fdopen(request_write, "w", encoding="utf-8")
        self._replies = reply_read
        self._reply_buffer = b""
        self._decoders = {
            name: codecs.getincrementaldecoder("utf-8")(errors="replace")
            for name in ("stdout", "stderr")
        }

    def _stop_host(self, grace=2.0):
        """Stop the host: let it leave on its own for `grace` seconds, then kill it."""
        host, self.host = self.host, None
        if host is None:
            return
        try:
            self._requests.close()
        except OSError:  # BrokenPipeError when the host is already gone
            pass
        try:
            host.wait(timeout=grace)  # closing its requests pipe asks it to leave
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(host.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        host.wait()
        host.stdout.close()
        host.stderr.close()
        os.close(self._replies)

    def _restart_host(self, grace=2.0):
        self._stop_host(grace)
        self._start_host()

    def _send(self, message):
        try:
            self._requests.write(json.dumps(message) + "\n")
            self._requests.flush()
        except (BrokenPipeError, ValueError) as e:
            raise HostDied() from e

    def _wait(self, silent):
        """Stream the host's output until its next reply other than an input request."""
        selector = selectors.DefaultSelector()
        selector.register(self.host.stdout, selectors.EVENT_READ, "stdout")
        selector.register(self.host.stderr, selectors.EVENT_READ, "stderr")
        selector.register(self._replies, selectors.EVENT_READ, "reply")
        try:
            while True:
                for key, _ in selector.select():
                    if key.data != "reply":
                        if not self._forward(key.data, silent):
                            selector.unregister(key.fileobj)
                        continue
                    data = os.read(self._replies, 65536)
                    if not data:
                        self._drain(silent)
                        raise HostDied()
                    self._reply_buffer += data
                    while b"\n" in self._reply_buffer:
                        line, self._reply_buffer = self._reply_buffer.split(b"\n", 1)
                        reply = json.loads(line)
                        # The host flushes its output before replying: show it first.
                        self._drain(silent)
                        if reply.get("op") == "input_request":
                            self._answer_input(reply)
                        else:
                            return reply
        finally:
            selector.close()

    def _forward(self, name, silent):
        """Copy what is waiting on the host's stdout/stderr; False at end of file."""
        stream = getattr(self.host, name)
        data = os.read(stream.fileno(), 65536)
        text = self._decoders[name].decode(data, final=not data)
        if text and not silent:
            self._stream(text, name)
        return bool(data)

    def _drain(self, silent):
        selector = selectors.DefaultSelector()
        for name in ("stdout", "stderr"):
            stream = getattr(self.host, name)
            if not stream.closed:
                selector.register(stream, selectors.EVENT_READ, name)
        try:
            while selector.get_map():
                ready = selector.select(timeout=0)
                if not ready:
                    break
                for key, _ in ready:
                    if not self._forward(key.data, silent):
                        selector.unregister(key.fileobj)
        finally:
            selector.close()

    def _answer_input(self, request):
        ask = self.getpass if request.get("password") else self.raw_input
        try:
            value = ask(request.get("prompt", ""))
        except (NotImplementedError, EOFError):  # StdinNotImplementedError: nobody to ask
            value = None
        self._send({"op": "input_reply", "value": value})

    # ---------------------------------------------------------------- jupyter

    def do_execute(self, code, silent, store_history=True, user_expressions=None,
                   allow_stdin=False, *, cell_meta=None, cell_id=None):
        if not code.strip():
            return self._ok()
        self._allow_stdin = allow_stdin  # raw_input() checks it; only IPythonKernel sets it
        try:
            self._send({"op": "execute", "code": code})
            reply = self._wait(silent)
        except KeyboardInterrupt:
            self._restart_host(grace=0)  # it's busy with the cell: it won't leave by itself
            return self._error("Interrupted", f"The cell was stopped. This started a new "
                                              f"{self.session_name} session: variables and "
                                              f"definitions from earlier cells are gone.")
        except HostDied:
            exit_code = self.host.wait()
            self._restart_host()
            return self._error("SessionEnded", f"The {self.session_name} session ended "
                                               f"(exit code {exit_code}). A new one has started: "
                                               f"variables and definitions from earlier "
                                               f"cells are gone.")
        if reply.get("status") == "error":
            return self._error(reply.get("ename", "Error"), reply.get("evalue", ""),
                               reply.get("traceback"))
        result = reply.get("result")
        if result is not None and not silent:
            self.send_response(self.iopub_socket, "execute_result", {
                "execution_count": self.execution_count,
                "data": {"text/plain": result},
                "metadata": {},
            })
        return self._ok()

    def do_shutdown(self, restart):
        self._stop_host()
        return {"status": "ok", "restart": restart}

    # ---------------------------------------------------------------- helpers

    def _stream(self, text, name="stdout"):
        self.send_response(self.iopub_socket, "stream", {"name": name, "text": text})

    def _ok(self):
        return {"status": "ok", "execution_count": self.execution_count,
                "payload": [], "user_expressions": {}}

    def _error(self, ename, evalue, traceback=None):
        content = {"ename": ename, "evalue": evalue,
                   "traceback": traceback or [f"{ename}: {evalue}"]}
        self.send_response(self.iopub_socket, "error", content)
        return {"status": "error", "execution_count": self.execution_count, **content}
