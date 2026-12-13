"""The four Tandoor tools, through Tandoor's API on loopback.

Tandoor is reached at 127.0.0.1:<port> with its domain as Host, never through
urllib: net.py refuses loopback, and these calls must not be redirected.
Each tool returns the text the model reads; move.py fixes that text, since the
recipe-tuner model is trained on it.
"""
import http.client
import json
import time
import urllib.parse
import uuid

import move

LIMIT = 8 * 2**20
SEARCH_RESULTS = 8
IMPORT_WAIT = 90


class Failed(Exception):
    """A message for the model, in French, with no secret in it."""


class Tandoor:
    def __init__(self, port, host, token):
        self.port, self.host, self.token = port, host, token

    def call(self, method, path, body=None, kind="application/json"):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        headers = {"Host": self.host, "Authorization": f"Bearer {self.token}", "Accept": "application/json",
                   "X-Forwarded-Proto": "https"}
        if body is not None:
            headers["Content-Type"] = kind
        try:
            conn.request(method, path, body=body, headers=headers)
            r = conn.getresponse()
            data = r.read(LIMIT + 1)
        except OSError as e:
            raise Failed(f"Tandoor ne répond pas ({e.__class__.__name__})") from None
        finally:
            conn.close()
        if r.status == 404:
            raise Failed("introuvable dans Tandoor")
        if r.status >= 300 or len(data) > LIMIT:
            raise Failed(f"Tandoor a répondu {r.status}")
        return json.loads(data) if data else None

    def search_recipes(self, query):
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise Failed("query doit être un texte de 1 à 200 caractères")
        q = urllib.parse.urlencode({"query": query.strip(), "page_size": SEARCH_RESULTS})
        found = self.call("GET", f"/api/recipe/?{q}")
        return move.listing(found.get("results", [])[:SEARCH_RESULTS])

    def get_recipe(self, id):
        if not isinstance(id, int) or isinstance(id, bool) or id < 1:
            raise Failed("id doit être un entier positif")
        return json.dumps(move.compact(self.call("GET", f"/api/recipe/{id}/")), ensure_ascii=False)

    def list_keywords(self):
        names, page = [], 1
        while page and page <= 20:
            found = self.call("GET", f"/api/keyword/?page_size=100&page={page}")
            names += [k.get("label") or k["name"] for k in found.get("results", [])]
            page = page + 1 if found.get("next") else None
        return "\n".join(sorted(names, key=str.casefold)) or "Aucun mot-clé dans Tandoor."

    def add_recipe(self, recipes):
        """Each entry: a recipe of the compact format, imported as the zip pack() writes;
        {"skip": reason} or {"choose": [...], "cut": [...]}, which add nothing."""
        if not isinstance(recipes, list) or not recipes or len(recipes) > 10:
            raise Failed("recipes doit être une liste de 1 à 10 entrées")
        lines = []
        for R in recipes:
            if not isinstance(R, dict):
                lines.append("ERREUR : chaque entrée doit être un objet")
            elif "skip" in R or "choose" in R:
                lines.append(move.pack(R))
            else:
                lines += self.add_one(R)
        return "\n".join(lines)

    def add_one(self, R):
        name = R.get("name")
        if not isinstance(name, str) or not name.strip():
            return ["ERREUR : une recette sans nom"]
        image = R.get("image", "")
        # bundle() reads a file path: only a web address may come from the model.
        if image and not (isinstance(image, str) and image.startswith(("https://", "http://"))):
            return [f"ERREUR : {name} : image doit être une adresse web"]
        R = {k: v for k, v in R.items() if k != "original"}
        try:
            data, note = move.bundle(R)
        except Exception as e:
            return [f"ERREUR : {name} : format compact invalide ({e.__class__.__name__}: {e})"]
        lines = [note] if note else []
        log = self.call("POST", "/api/import/", *multipart(data))
        recipe = self.imported(log["import_id"], name)
        lines.append(f"Ajoutée à Tandoor : {name} (id {recipe}) https://{self.host}/recipe/{recipe}/")
        return lines

    def imported(self, log_id, name):
        """The id of the recipe an import made, once Tandoor's import thread is done.

        Tandoor tags each import's recipes with a keyword of its own ("Import 10"),
        made for that import: it is deleted once the recipe is found, so the
        recipe keeps only its keywords."""
        deadline = time.monotonic() + IMPORT_WAIT
        while True:
            log = self.call("GET", f"/api/import-log/{int(log_id)}/")
            if not log.get("running"):
                break
            if time.monotonic() > deadline:
                raise Failed(f"Tandoor importe encore {name} : regarde ses imports dans un moment")
            time.sleep(1)
        keyword = log.get("keyword") or {}
        if not log.get("imported_recipes") or not keyword.get("id"):
            raise Failed(f"Tandoor n'a pas importé {name} : {(log.get('msg') or '').strip()[-300:]}")
        found = self.call("GET", f"/api/recipe/?keywords={int(keyword['id'])}&page_size=1")
        if not found.get("results"):
            raise Failed(f"Tandoor a importé {name} mais ne la retrouve pas")
        self.call("DELETE", f"/api/keyword/{int(keyword['id'])}/")
        return int(found["results"][0]["id"])


def multipart(zipped):
    """The body and content type of Tandoor's import form: one zip, duplicates kept.

    The model checks Tandoor before searching, so a same-named recipe was asked for."""
    boundary = uuid.uuid4().hex
    parts = []
    for field, value in (("type", "DEFAULT"), ("duplicates", "true"), ("meal_plans", "false"),
                         ("shopping_lists", "false"), ("nutrition_per_serving", "false")):
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{field}"\r\n\r\n{value}\r\n'.encode())
    parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="recipe.zip"\r\n'
                 f'Content-Type: application/zip\r\n\r\n'.encode() + zipped + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"
