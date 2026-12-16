"""What the checks on the installed app share. Run on the server with
passwordless sudo. Secrets are read from the root-only env file into memory,
never onto a command line: sudo logs its arguments.

The offline test has its own copy of call and tool, so adding a case there
makes no live check due.
"""

import json
import subprocess
import urllib.error
import urllib.request

APP = "cheruby-recipes-mcp"
ENV = f"/var/www/{APP}/recipes.env"


def sudo(*args):
    return subprocess.run(["sudo", "-n", *args], capture_output=True, text=True)


def env(key):
    return sudo("sed", "-n", f"s/^{key}=//p", ENV).stdout.strip()


def call(method, params=None, token=None, port=None):
    """One request to the server's /mcp: (HTTP status, parsed JSON or text)."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode()
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"http://127.0.0.1:{port}/mcp", body, h)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=180) as r:
            status, data = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, data = e.code, e.read()
    try:
        return status, json.loads(data)
    except ValueError:
        return status, data.decode()


def tool(name, arguments, port, token):
    """The text and error flag of one tool call."""
    status, body = call("tools/call", {"name": name, "arguments": arguments}, token=token, port=port)
    result = body["result"] if isinstance(body, dict) and "result" in body else {}
    return (result.get("content") or [{"text": str(body)}])[0]["text"], result.get("isError")
