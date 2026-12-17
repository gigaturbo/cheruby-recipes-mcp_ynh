"""The cheruby-recipes-mcp command.

    cheruby-recipes-mcp serve                   the service runs this
    sudo cheruby-recipes-mcp status [--json]    the server's version and tools, and whether Tandoor answers
    sudo cheruby-recipes-mcp token [--new] [--json]

status and token read recipes.env beside this folder (root only, hence sudo),
or the file RECIPES_ENV names, and call the running server's own /mcp.
Exit 0 done, 1 Tandoor does not answer, 2 wrong usage or no server.
"""
import json
import os
import subprocess
import sys
import urllib.request

# Run with python3 -I, which leaves the script's folder off the path.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

APP = "cheruby-recipes-mcp"


def settings():
    path = os.environ.get("RECIPES_ENV") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                                         "recipes.env")
    with open(path, encoding="utf-8") as f:
        return dict(line.rstrip("\n").split("=", 1) for line in f if "=" in line)


def call(env, method, params=None):
    """One request to the running server, through a direct opener: net.py is not installed here."""
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{env['RECIPES_PORT']}/mcp", body, {
        "Authorization": f"Bearer {env['RECIPES_TOKEN']}", "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream"})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=120) as r:
        return json.load(r)["result"]


def main(argv):
    command, flags = (argv[0] if argv else ""), set(argv[1:])
    if command == "serve":
        import server
        return server.serve()
    if command not in ("status", "token") or flags - {"--json", "--new"} or ("--new" in flags and command != "token"):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        env = settings()
    except OSError as e:
        print(f"{APP}: cannot read the settings ({e.strerror}): run it with sudo", file=sys.stderr)
        return 2
    address = f"http://127.0.0.1:{env.get('RECIPES_PORT')}/mcp"

    if command == "token":
        if "--new" in flags:
            # The panel's button stays the one place that renders the files and restarts the service.
            ran = subprocess.run(["yunohost", "app", "action", "run", APP, "main.mcp.new_token"],
                                 stdout=subprocess.DEVNULL)
            if ran.returncode:
                print(f"{APP}: the panel's New token action failed (run it with sudo)", file=sys.stderr)
                return 2
            env = settings()
        if "--json" in flags:
            print(json.dumps({"address": address, "token": env["RECIPES_TOKEN"]}))
        else:
            print(f"Address: {address}\nToken:   {env['RECIPES_TOKEN']}")
        print("Give both to each MCP client that uses the tools, as the server `tandoor`.", file=sys.stderr)
        return 0

    try:
        version = call(env, "initialize", {"protocolVersion": "2025-06-18"})["serverInfo"]["version"]
        tools = [t["name"] for t in call(env, "tools/list")["tools"]]
        probe = call(env, "tools/call", {"name": "search_recipes", "arguments": {"query": "a"}})
    except (OSError, ValueError, KeyError) as e:
        print(f"{APP}: the server at {address} does not answer ({e.__class__.__name__})", file=sys.stderr)
        return 2
    tandoor = not probe.get("isError")
    if "--json" in flags:
        print(json.dumps({"version": version, "address": address, "tools": tools, "tandoor": tandoor}))
    else:
        print(f"Version: {version}\nAddress: {address}\nTools:   {', '.join(tools)}\n"
              f"Tandoor: {'answers' if tandoor else probe['content'][0]['text']}")
    return 0 if tandoor else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
