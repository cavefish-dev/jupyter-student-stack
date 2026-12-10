"""Helpers for end-to-end tests through real kernel processes (kernelspecs must be installed)."""

import pytest
from jupyter_client.manager import start_new_kernel


def start(name):
    km, client = start_new_kernel(kernel_name=name, startup_timeout=60)
    return km, client


@pytest.fixture(scope="module")
def kernel(request):
    km, client = start(request.module.KERNEL)
    yield Session(km, client)
    client.stop_channels()
    km.shutdown_kernel(now=True)


class Session:
    def __init__(self, km, client):
        self.km = km
        self.client = client

    def run(self, code, timeout=60, **kwargs):
        """Run a cell; return (reply content, stdout, stderr, result, error content)."""
        out, err, results, errors = [], [], [], []

        def hook(msg):
            content = msg["content"]
            if msg["msg_type"] == "stream":
                (out if content["name"] == "stdout" else err).append(content["text"])
            elif msg["msg_type"] == "execute_result":
                results.append(content["data"]["text/plain"])
            elif msg["msg_type"] == "error":
                errors.append(content)

        reply = self.client.execute_interactive(code, output_hook=hook, timeout=timeout, **kwargs)
        return Result(reply["content"], "".join(out), "".join(err),
                      results[0] if results else None, errors[0] if errors else None)


class Result:
    def __init__(self, reply, stdout, stderr, result, error):
        self.reply, self.stdout, self.stderr, self.result, self.error = reply, stdout, stderr, result, error
        self.status = reply["status"]

    def __repr__(self):
        return f"Result({self.status!r}, out={self.stdout!r}, err={self.stderr!r}, result={self.result!r}, error={self.error!r})"
