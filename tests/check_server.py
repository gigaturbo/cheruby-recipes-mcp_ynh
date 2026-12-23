"""The tool server on loopback, against a stand-in Tandoor and stand-in pages.
Run from the project root, with no network needed:

    python3 -I tests/check_server.py

Starts app/cli.py serve as the unit does, and checks: the refusals (no token,
a wrong one, one a character off, an Origin, another Host, a short configured
token), the protocol, the tools exactly as mcp-tools.json declares them, the
text of each Tandoor tool as move.py makes it, the zip add_recipe imports, and
that no fetch reaches loopback or the LAN in any spelling, nor by a redirect,
and that a page sent a byte at a time ends at the deadline.

call() is shared with tests/live/. Prints one line per check, exits 1 if any fails.
"""
import contextlib
import http.server
import io
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
import move  # noqa: E402
import net  # noqa: E402
import server  # noqa: E402

TOKEN = "t" * 47 + "x"
TANDOOR_TOKEN = "tda_stand_in"
HOST = "miam.example"
# A recipe as the model writes it, and Tandoor's form of it.
ANSWER = {"name": "Tiramisu", "description": "Le classique.", "source_url": "https://example.com/tiramisu",
          "servings": 6, "servings_text": "personnes", "working_time": 30, "waiting_time": 240,
          "keywords": ["Dessert", "Italie"],
          "steps": [["", 0, [[3, None, "Oeuf", "jaunes"], [100, "g", "Sucre", ""], [250, "g", "Mascarpone", ""]],
                     ["Fouetter les jaunes avec le sucre.", "Ajouter le mascarpone."]],
                    ["Variantes", 0, [], ["Sans alcool : remplacer le marsala par du café."]]]}
RESULTS = [{"id": n, "name": f"Recette {n}", "keywords": [{"id": 1, "label": "Dessert"}]} for n in range(1, 11)]


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def call(method, params=None, token=TOKEN, port=None, headers=None, raw=None, verb="POST"):
    """One request to a server's /mcp: (HTTP status, parsed JSON or text)."""
    body = raw if raw is not None else json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                                                    "params": params or {}}).encode()
    h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if token:
        h["Authorization"] = f"Bearer {token}"
    h.update(headers or {})
    req = urllib.request.Request(f"http://127.0.0.1:{port}/mcp", body if verb == "POST" else None, h, method=verb)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=180) as r:
            status, data = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, data = e.code, e.read()
    try:
        return status, json.loads(data)
    except ValueError:
        return status, data.decode()


def oversized(port):
    """The status of a POST announcing a body over the cap, sent without the body."""
    import http.client
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.putrequest("POST", "/mcp")
    for k, v in (("Authorization", f"Bearer {TOKEN}"), ("Content-Type", "application/json"),
                 ("Content-Length", str(2**20 + 1))):
        conn.putheader(k, v)
    conn.endheaders()
    status = conn.getresponse().status
    conn.close()
    return status


def tool(name, arguments, port, token=TOKEN):
    """The text and error flag of one tool call."""
    status, body = call("tools/call", {"name": name, "arguments": arguments}, token=token, port=port)
    result = body["result"] if isinstance(body, dict) and "result" in body else {}
    return (result.get("content") or [{"text": str(body)}])[0]["text"], result.get("isError")


class Stand(http.server.BaseHTTPRequestHandler):
    """Tandoor's API as the tools use it, and a page and photo for the fetch checks."""
    seen, imports, polls, hop = [], [], [0], [""]

    def send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.seen.append((self.headers.get("Host"), self.headers.get("Authorization"), self.path))
        p = self.path
        if p.startswith("/api/recipe/?query="):
            return self.send(200, {"count": 10, "results": RESULTS})
        if p == "/api/recipe/12/":
            return self.send(200, move.native(json.loads(json.dumps(ANSWER))))
        if p.startswith("/api/keyword/"):
            return self.send(200, {"results": [{"id": 1, "label": "Dessert"}, {"id": 2, "label": "apéritif"}],
                                   "next": None})
        if p == "/api/import-log/5/":
            self.polls[0] += 1
            done = self.polls[0] > 1
            return self.send(200, {"id": 5, "running": not done, "imported_recipes": int(done),
                                   "keyword": {"id": 77} if done else None, "msg": ""})
        if p == "/api/recipe/?keywords=77&page_size=1":
            return self.send(200, {"results": [{"id": 42, "name": "Tiramisu"}]})
        if p == "/page":
            return self.send(200, b"<html><body>secret du LAN</body></html>", "text/html")
        if p == "/slow":
            self.send_response(200)
            self.send_header("Content-Length", "1000")
            self.end_headers()
            try:
                for _ in range(1000):
                    self.wfile.write(b"x")
                    self.wfile.flush()
                    time.sleep(0.2)
            except OSError:
                pass
            return
        if p == "/hop":
            self.send_response(302)
            self.send_header("Location", self.hop[0])
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send(404, {"detail": "Not found."})

    def do_POST(self):
        self.seen.append((self.headers.get("Host"), self.headers.get("Authorization"), self.path))
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.imports.append(body)
        self.send(200, {"import_id": 5})

    def do_DELETE(self):
        self.seen.append((self.headers.get("Host"), self.headers.get("Authorization"), "DELETE " + self.path))
        self.send(204, b"")

    def log_message(self, *args):
        pass


def standing(address="127.0.0.1"):
    s = http.server.ThreadingHTTPServer((address, 0), Stand)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


def start(port, stand_port, token=TOKEN):
    env = dict(os.environ, RECIPES_PORT=str(port), RECIPES_TOKEN=token, TANDOOR_PORT=str(stand_port),
               TANDOOR_HOST=HOST, TANDOOR_TOKEN=TANDOOR_TOKEN)
    p = subprocess.Popen([sys.executable, "-I", os.path.join(ROOT, "app", "cli.py"), "serve"], env=env,
                         stderr=subprocess.PIPE, text=True)
    if token == TOKEN:
        line = p.stderr.readline()
        if "MCP at" not in line:
            raise SystemExit(f"the server did not start: {line}{p.stderr.read()}")
    return p


def zipped_recipe(body):
    """The recipe.json and file names of the zip in an import form body."""
    part = body[body.index(b'name="files"'):]
    data = part.split(b"\r\n\r\n", 1)[1].rsplit(b"\r\n--", 1)[0]
    inner = zipfile.ZipFile(io.BytesIO(zipfile.ZipFile(io.BytesIO(data)).read("1.zip")))
    return json.loads(inner.read("recipe.json")), inner.namelist()


def checks(port, stand):
    sp = stand.server_port
    yield "no token gets 401", call("tools/list", token=None, port=port)[0] == 401
    yield "a wrong token gets 401", call("tools/list", token="w" * 48, port=port)[0] == 401
    yield "a token one character off gets 401", call("tools/list", token=TOKEN[:-1] + "y", port=port)[0] == 401
    yield "a request with an Origin gets 401", \
        call("tools/list", port=port, headers={"Origin": "http://evil.example"})[0] == 401
    yield "another Host gets 403", call("tools/list", port=port, headers={"Host": "evil.example"})[0] == 403
    yield "GET gets 405", call("", port=port, verb="GET")[0] == 405
    yield "a body announced over 1 MB gets 413 before it is read", oversized(port) == 413
    yield "a notification gets 202", call("", port=port, raw=b'{"jsonrpc":"2.0","method":"notifications/initialized"}')[0] == 202
    status, body = call("initialize", {"protocolVersion": "2025-06-18"}, port=port)
    yield "initialize answers the version asked", body["result"]["protocolVersion"] == "2025-06-18"

    with open(os.path.join(ROOT, "app", "mcp-tools.json"), encoding="utf-8") as f:
        declared = [{"name": t["function"]["name"], "description": t["function"]["description"],
                     "inputSchema": t["function"]["parameters"]} for t in json.load(f)]
    yield "tools/list is mcp-tools.json, word for word", call("tools/list", port=port)[1]["result"]["tools"] == declared

    text, err = tool("search_recipes", {"query": "tarte"}, port)
    yield "search_recipes prints listing() of the first 8", not err and text == move.listing(RESULTS[:8])
    yield "Tandoor is called on loopback with its domain and its own token", \
        all(h == HOST and a == f"Bearer {TANDOOR_TOKEN}" for h, a, p in Stand.seen if "/api/" in p)
    text, err = tool("get_recipe", {"id": 12}, port)
    yield "get_recipe prints compact() of Tandoor's recipe", \
        not err and json.loads(text) == move.compact(move.native(json.loads(json.dumps(ANSWER))))
    yield "an unknown id is an error", tool("get_recipe", {"id": 999}, port)[1] is True
    yield "an id that is not an integer is an error", tool("get_recipe", {"id": "12"}, port)[1] is True
    yield "list_keywords prints one name a line", tool("list_keywords", {}, port)[0] == "apéritif\nDessert"
    yield "an unknown tool is an error", tool("delete_everything", {}, port)[1] is True
    yield "an unexpected argument is an error", tool("search_recipes", {"query": "a", "x": 1}, port)[1] is True

    text, err = tool("add_recipe", {"recipes": [dict(ANSWER, image=f"http://127.0.0.1:{sp}/photo.jpg",
                                                     original="/etc/passwd")]}, port)
    recipe, names = zipped_recipe(Stand.imports[-1])
    yield "add_recipe imports native() of the answer", recipe == move.native(json.loads(json.dumps(ANSWER)))
    yield "a photo on loopback is not fetched, and said so", "NO IMAGE" in text and names == ["recipe.json"]
    yield "add_recipe says the recipe's id and page", f"(id 42) https://{HOST}/recipe/42/" in text and not err
    yield "the import's own keyword is deleted", ("DELETE /api/keyword/77/" in [p for _, _, p in Stand.seen])
    count = len(Stand.imports)
    text, err = tool("add_recipe", {"recipes": [dict(ANSWER, image="/etc/passwd")]}, port)
    yield "a file path as image is refused before any import", "ERREUR" in text and len(Stand.imports) == count
    text, err = tool("add_recipe", {"recipes": [{"skip": "la recette est coupée"},
                                                {"choose": ["A", "B"], "cut": ["C"]}]}, port)
    yield "skip and choose add nothing and print pack()'s lines", \
        text == "SKIP: la recette est coupée\nCHOOSE: A, B | CUT: C" and len(Stand.imports) == count

    hits = len([s for s in Stand.seen if s[2] == "/page"])
    for url in (f"http://127.0.0.1:{sp}/page", f"http://localhost:{sp}/page", f"http://2130706433:{sp}/page",
                f"http://0x7f000001:{sp}/page", f"http://[::ffff:127.0.0.1]:{sp}/page", f"http://[::1]:{sp}/page",
                "http://169.254.169.254/latest/meta-data/", "http://10.255.255.1/", "file:///etc/passwd"):
        text, _ = tool("read_page", {"url": url}, port)
        yield f"read_page refuses {url}", text.startswith("ERREUR")
    text, _ = tool("pick_recipes", {"urls": [f"http://127.0.0.1:{sp}/page"]}, port)
    yield "pick_recipes refuses loopback too", "secret du LAN" not in text
    yield "no fetch reached the stand-in page", len([s for s in Stand.seen if s[2] == "/page"]) == hits


def unit_checks():
    """In-process: net.py's address judge, redirect and deadline, and the journal line of a search."""
    for address, ok in (("127.0.0.1", False), ("10.1.2.3", False), ("192.168.1.5", False), ("172.16.0.1", False),
                        ("169.254.169.254", False), ("100.64.0.1", False), ("0.0.0.0", False), ("::1", False),
                        ("::ffff:127.0.0.1", False), ("fe80::1", False), ("fd00::1", False), ("224.0.0.1", False),
                        ("8.8.8.8", True), ("2606:4700:4700::1111", True)):
        yield f"net.public({address}) is {ok}", net.public(address) is ok
    first, second = standing("127.0.0.2"), standing()
    Stand.hop[0] = f"http://127.0.0.1:{second.server_port}/page"
    judge, net.public = net.public, lambda a: a == "127.0.0.2"
    net.install()
    try:
        page = urllib.request.urlopen(f"http://127.0.0.2:{first.server_port}/page", timeout=10).read()
        yield "an allowed host is read", b"secret" in page
        before = len(Stand.seen)
        try:
            urllib.request.urlopen(f"http://127.0.0.2:{first.server_port}/hop", timeout=10).read()
            refused = False
        except urllib.error.URLError as e:
            refused = isinstance(e.reason, net.Refused)
        yield "its redirect to loopback is refused before any request", refused and len(Stand.seen) == before + 1
        net.DEADLINE, began = 1, time.monotonic()
        try:
            urllib.request.urlopen(f"http://127.0.0.2:{first.server_port}/slow", timeout=10).read()
            ended = False
        except TimeoutError:
            ended = time.monotonic() - began < 3
        yield "a response trickling past the deadline ends as a timeout", ended
    finally:
        net.public, net.DEADLINE = judge, 30
        first.shutdown()
        second.shutdown()
    run = move.run
    try:
        for what, printed, outcome in (("only its query headers", "## tarte\n## flan", " empty "),
                                       ("a recipe", "## tarte\n1. Tarte | x\n   https://x.fr\n## flan", " ok ")):
            move.run, journal = (lambda _, printed=printed: printed), io.StringIO()
            with contextlib.redirect_stdout(journal):
                server.answer(None, {"method": "tools/call", "params": {"name": "find_recipes",
                                                                        "arguments": {"queries": ["tarte", "flan"]}}})
            yield f"a search printing {what} is journaled {outcome.strip()}", outcome in journal.getvalue()
    finally:
        move.run = run


def main():
    results = list(unit_checks())
    stand = standing()
    short = start(free_port(), stand.server_port, token="s" * 31)
    results.append(("a configured token under 32 characters stops the server", short.wait(timeout=20) == 2))
    port = free_port()
    server = start(port, stand.server_port)
    try:
        results += list(checks(port, stand))
    finally:
        server.terminate()
        stand.shutdown()
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    passed = sum(ok for _, ok in results)
    print(f"{passed} of {len(results)}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
