"""The MCP tool server: streamable HTTP on loopback, stateless, JSON answers.

POST /mcp only. Every request must carry the token (Authorization: Bearer)
and no Origin (a browser page sends one, an MCP client none), to a loopback
Host. The tools are served as mcp-tools.json declares them; the web ones
run move.py, beside this file, through net.py's checks.

Settings come from the environment (the app's root-only env file):
RECIPES_PORT, RECIPES_TOKEN, TANDOOR_PORT, TANDOOR_HOST, TANDOOR_TOKEN.
"""
import hmac
import http.server
import json
import os
import sys
import threading
import time

import move
import net
import tandoor

HERE = os.path.dirname(os.path.abspath(__file__))
VERSION = "0.3.0"
MIN_TOKEN = 32
BODY_LIMIT = 2**20
# The newest first; an unknown version asked for gets the newest.
PROTOCOLS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
# Web tools at once: each may open ten connections.
BUSY = threading.BoundedSemaphore(4)


def declared():
    """The tools as MCP lists them, from mcp-tools.json."""
    with open(os.path.join(HERE, "mcp-tools.json"), encoding="utf-8") as f:
        return [{"name": t["function"]["name"], "description": t["function"]["description"],
                 "inputSchema": t["function"]["parameters"]} for t in json.load(f)]


def texts(value, field, most):
    if (not isinstance(value, list) or not 1 <= len(value) <= most
            or not all(isinstance(v, str) and 0 < len(v) <= 2000 for v in value)):
        raise tandoor.Failed(f"{field} doit être une liste de 1 à {most} textes")
    return value


def address(value):
    if not isinstance(value, str) or not value.startswith(("https://", "http://")) or len(value) > 2000:
        raise tandoor.Failed("url doit être une adresse web")
    return value


def run(store, name, args):
    """The text a tool returns. Raises tandoor.Failed with a message for the model."""
    expected = {"find_recipes": {"queries"}, "read_page": {"url"}, "pick_recipes": {"urls"},
                "add_recipe": {"recipes"}, "search_recipes": {"query"}, "get_recipe": {"id"},
                "list_keywords": set()}
    if name not in expected:
        raise tandoor.Failed(f"outil inconnu : {name}")
    if not isinstance(args, dict) or set(args) != expected[name]:
        raise tandoor.Failed(f"arguments attendus : {', '.join(sorted(expected[name])) or 'aucun'}")
    if name == "find_recipes":
        return move.run({"search": texts(args["queries"], "queries", 5)})
    if name == "read_page":
        return move.run({"read": address(args["url"])})
    if name == "pick_recipes":
        return move.run({"pick": [address(u) for u in texts(args["urls"], "urls", 5)]})
    if name == "search_recipes":
        return store.search_recipes(args["query"])
    if name == "get_recipe":
        return store.get_recipe(args["id"])
    if name == "add_recipe":
        return store.add_recipe(args["recipes"])
    return store.list_keywords()


def brief(args):
    """The arguments, short, for the log: no recipe body, no long text."""
    if not isinstance(args, dict):
        return "?"
    if isinstance(args.get("recipes"), list):
        return "recipes=" + ",".join(str(r.get("name") or next(iter(r), "?"))[:40]
                                     for r in args["recipes"] if isinstance(r, dict))
    return " ".join(f"{k}={json.dumps(v, ensure_ascii=False)[:120]}" for k, v in args.items())


def answer(store, msg):
    """The JSON-RPC result or error object for one request."""
    method, params = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        asked = params.get("protocolVersion")
        return {"result": {"protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
                           "capabilities": {"tools": {"listChanged": False}},
                           "serverInfo": {"name": "cheruby-recipes-mcp", "version": VERSION}}}
    if method == "ping":
        return {"result": {}}
    if method == "tools/list":
        return {"result": {"tools": declared()}}
    if method != "tools/call":
        return {"error": {"code": -32601, "message": f"unknown method {method}"}}
    name, args = params.get("name"), params.get("arguments") or {}
    start, failed = time.monotonic(), False
    with BUSY:
        try:
            text, outcome = run(store, name, args), "ok"
        except tandoor.Failed as e:
            text, failed, outcome = f"ERREUR : {e}", True, "refused"
        except Exception as e:  # a bug: the client still gets an answer, the journal the type
            text, failed, outcome = "ERREUR : erreur interne du serveur", True, f"crashed {e.__class__.__name__}"
    # Query headers alone: no recipe found, or the search engine blocked the server (F-M-4 counts these).
    if name == "find_recipes" and outcome == "ok" and all(l.startswith("## ") for l in text.splitlines()):
        outcome = "empty"
    print(f"{name} {brief(args)} {outcome} {time.monotonic() - start:.1f}s", flush=True)
    return {"result": {"content": [{"type": "text", "text": text}], "isError": failed}}


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "cheruby-recipes-mcp"
    timeout = 30

    def reply(self, status, body=b"", kind="text/plain"):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        if status == 405:
            self.send_header("Allow", "POST")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self):
        given = (self.headers.get("Authorization") or "").encode()
        return hmac.compare_digest(given, self.server.bearer) and "Origin" not in self.headers

    def do_POST(self):
        if self.path != "/mcp":
            return self.reply(404)
        if not self.allowed():
            return self.reply(401, b"missing or wrong token\n")
        if self.headers.get("Host") not in self.server.hosts:
            return self.reply(403, b"wrong host\n")
        if "Transfer-Encoding" in self.headers:
            return self.reply(411)
        length = int(self.headers.get("Content-Length") or 0)
        if length > BODY_LIMIT:
            return self.reply(413)
        try:
            msg = json.loads(self.rfile.read(length))
        except ValueError:
            return self.rpc(None, {"error": {"code": -32700, "message": "parse error"}}, 400)
        if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
            return self.rpc(None, {"error": {"code": -32600, "message": "invalid request"}}, 400)
        if "id" not in msg:  # a notification or a response: nothing to answer
            return self.reply(202)
        self.rpc(msg["id"], answer(self.server.store, msg))

    def rpc(self, id, outcome, status=200):
        body = json.dumps({"jsonrpc": "2.0", "id": id, **outcome}, ensure_ascii=False).encode()
        self.reply(status, body, "application/json")

    def do_GET(self):
        self.reply(405)

    do_DELETE = do_PUT = do_GET

    def log_message(self, format, *args):
        pass


def serve():
    env = os.environ
    token = env.get("RECIPES_TOKEN", "")
    if len(token) < MIN_TOKEN:
        print(f"cheruby-recipes-mcp: RECIPES_TOKEN is missing or shorter than {MIN_TOKEN} characters.", file=sys.stderr)
        return 2
    if not env.get("TANDOOR_TOKEN") or not env.get("TANDOOR_HOST"):
        print("cheruby-recipes-mcp: TANDOOR_TOKEN or TANDOOR_HOST is missing.", file=sys.stderr)
        return 2
    port = int(env.get("RECIPES_PORT", "8774"))
    store = tandoor.Tandoor(int(env.get("TANDOOR_PORT", "8095")), env["TANDOOR_HOST"], env["TANDOOR_TOKEN"])
    for key in ("RECIPES_TOKEN", "TANDOOR_TOKEN"):
        env.pop(key, None)
    net.install()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.daemon_threads = True
    server.bearer, server.store = f"Bearer {token}".encode(), store
    server.hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
    # The package waits for this line before calling the service started.
    print(f"cheruby-recipes-mcp: MCP at http://127.0.0.1:{port}/mcp", file=sys.stderr, flush=True)
    server.serve_forever()
