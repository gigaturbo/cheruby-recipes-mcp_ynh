"""Reach the server through Whoopy, as its MCP clients do. Run from the project
root on the server, with passwordless sudo and Whoopy installed:

    python3 -I tests/live/gateway.py

Disruptive: makes a LiteLLM key valid ten minutes with Whoopy's master key,
read from its root-only env file into memory, and deletes it at the end. A
run cut short leaves it to expire.

Checks that /mcp/tandoor refuses a request without a key; that a key lists
the seven tools as `tandoor-<tool>` with the descriptions of mcp-tools.json,
the ones the model was trained on; that a search reaches the live Tandoor;
that none of it wakes the AI machine; and that the deleted key is refused.

Prints one line per check and exits 1 if any fails.
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, os.pardir, os.pardir)
SERVER = "tandoor"
WHOOPY = "/var/www/whoopy"


def sudo(*args):
    return subprocess.run(["sudo", "-n", *args], capture_output=True, text=True)


def master_key():
    return sudo("sed", "-n", "s/^LITELLM_MASTER_KEY=//p", f"{WHOOPY}/whoopy.env").stdout.strip().strip("'\"")


def last_wake():
    return sudo(f"{WHOOPY}/bin/whoopy", "status").stdout.splitlines()[1:]


def post(url, body, key=None, session=None):
    """(status, parsed JSON or None, session id) of one request; an event stream gives its last message."""
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if key:
        h["Authorization"] = f"Bearer {key}"
    if session:
        h["mcp-session-id"] = session
    req = urllib.request.Request(url, json.dumps(body).encode(), h)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=60) as r:
            status, kind, data, session = r.status, r.headers.get("Content-Type", ""), r.read().decode(), \
                r.headers.get("mcp-session-id", session)
    except urllib.error.HTTPError as e:
        return e.code, None, session
    if "event-stream" in kind:
        data = ([line[5:] for line in data.splitlines() if line.startswith("data:")] or [""])[-1]
    try:
        return status, json.loads(data), session
    except ValueError:
        return status, None, session


def checks():
    base = f"http://127.0.0.1:{sudo('yunohost', 'app', 'setting', 'whoopy', 'port').stdout.strip()}"
    mcp = f"{base}/mcp/{SERVER}"
    master = master_key()
    yield "the master key is readable", bool(master)
    woke = last_wake()
    request = {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}
    yield "no key gets 401", post(mcp, request)[0] == 401
    status, made, _ = post(f"{base}/key/generate", {"key_alias": "cheruby-recipes-mcp-check", "duration": "10m"},
                           key=master)
    key = (made or {}).get("key")
    yield "a temporary key is made", status == 200 and bool(key)
    if not key:
        return
    try:
        hello = {"jsonrpc": "2.0", "id": 0, "method": "initialize",
                 "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                            "clientInfo": {"name": "cheruby-recipes-mcp-check", "version": "1"}}}
        status, _, session = post(mcp, hello, key=key)
        yield "the key opens a session", status == 200
        post(mcp, {"jsonrpc": "2.0", "method": "notifications/initialized"}, key=key, session=session)
        _, listed, _ = post(mcp, request, key=key, session=session)
        tools = {t["name"]: t["description"] for t in ((listed or {}).get("result") or {}).get("tools", [])}
        with open(os.path.join(ROOT, "app", "mcp-tools.json"), encoding="utf-8") as f:
            trained = {f"{SERVER}-{t['function']['name']}": t["function"]["description"] for t in json.load(f)}
        yield f"it lists the seven tools as {SERVER}-<tool>, as trained", tools == trained
        call = {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": f"{SERVER}-search_recipes", "arguments": {"query": "pain"}}}
        _, answer, _ = post(mcp, call, key=key, session=session)
        result = (answer or {}).get("result") or {}
        text = "".join(c.get("text", "") for c in result.get("content", []))
        yield f"a search reaches Tandoor: {text.splitlines()[0] if text else answer}", \
            not result.get("isError") and (". " in text or "Aucune recette" in text)
        yield "none of it woke the AI machine", last_wake() == woke
    finally:
        deleted = post(f"{base}/key/delete", {"keys": [key]}, key=master)[0]
    yield "the temporary key is deleted and refused", deleted == 200 and post(mcp, request, key=key)[0] in (401, 403)


def main():
    results = list(checks())
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    passed = sum(ok for _, ok in results)
    print(f"{passed} of {len(results)}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
