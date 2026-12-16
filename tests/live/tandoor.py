"""Add one recipe to the live Tandoor through the installed server, check it, delete it.
Run from the project root on the server, with passwordless sudo:

    python3 -I tests/live/tandoor.py

Disruptive: a test recipe named "TEST cheruby-recipes-mcp ..." exists in
Tandoor for the few seconds the check takes, and the import stays in
Tandoor's import log. The recipe is deleted even when a check fails, with
every keyword, food and unit created while it ran: one a person adds in
Tandoor during those seconds goes too. A run cut short leaves them to delete
by hand.

Checks that add_recipe imports it with its photo, fetched from a public
address through two redirects; that get_recipe and search_recipes find it;
that the import's own keyword was deleted; and that the delete took.

Prints one line per check and exits 1 if any fails.
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
# app/ first: this script is named tandoor.py too.
sys.path[:0] = [os.path.join(HERE, os.pardir, os.pardir, "app"), HERE]
from _live import env, tool  # noqa: E402
from tandoor import Failed, Tandoor  # noqa: E402

# The offline test's recipe, copied so that editing it makes no live check due.
ANSWER = {"name": "Tiramisu", "description": "Le classique.", "source_url": "https://example.com/tiramisu",
          "servings": 6, "servings_text": "personnes", "working_time": 30, "waiting_time": 240,
          "keywords": ["Dessert", "Italie"],
          "steps": [["", 0, [[3, None, "Oeuf", "jaunes"], [100, "g", "Sucre", ""], [250, "g", "Mascarpone", ""]],
                     ["Fouetter les jaunes avec le sucre.", "Ajouter le mascarpone."]],
                    ["Variantes", 0, [], ["Sans alcool : remplacer le marsala par du café."]]]}

PHOTO = "https://commons.wikimedia.org/wiki/Special:FilePath/Tiramisu_-_Raffaele_Diomede.jpg?width=800"


KINDS = ["keyword", "food", "unit"]


def import_keywords(api):
    found = api.call("GET", "/api/keyword/?query=Import&page_size=100")
    return sorted(k["name"] for k in found.get("results", []) if k["name"].startswith("Import "))


def ids(api, kind):
    """Every id of a kind: Tandoor keeps a keyword, food or unit after its last recipe goes."""
    found, page = set(), 1
    while page:
        listed = api.call("GET", f"/api/{kind}/?page_size=100&page={page}")
        found |= {x["id"] for x in listed["results"]}
        page = page + 1 if listed.get("next") else None
    return found


def checks():
    token, port = env("RECIPES_TOKEN"), int(env("RECIPES_PORT"))
    api = Tandoor(int(env("TANDOOR_PORT")), env("TANDOOR_HOST"), env("TANDOOR_TOKEN"))
    name = f"TEST cheruby-recipes-mcp {time.strftime('%Y%m%d%H%M%S')}"
    before = import_keywords(api)
    held = {kind: ids(api, kind) for kind in KINDS}
    start = time.monotonic()
    text, err = tool("add_recipe", {"recipes": [dict(ANSWER, name=name, image=PHOTO)]}, port, token=token)
    took = time.monotonic() - start
    found = re.search(r"\(id (\d+)\)", text)
    yield f"add_recipe imports it in {took:.0f} s: {text.splitlines()[-1] if text else err}", \
        not err and found is not None
    if not found:
        return
    id = int(found.group(1))
    try:
        recipe = api.call("GET", f"/api/recipe/{id}/")
        yield "Tandoor holds it under its name", recipe["name"] == name
        yield "it has its photo", bool(recipe.get("image"))
        compact, err = tool("get_recipe", {"id": id}, port, token=token)
        # Tandoor files an ingredient under a food it already holds, whatever its case.
        yield "get_recipe gives it back", \
            not err and json.loads(compact)["name"] == name and "mascarpone" in compact.casefold()
        listed, err = tool("search_recipes", {"query": name}, port, token=token)
        yield "search_recipes finds it", not err and f"{id}. {name}" in listed
        yield "its import keyword is gone", import_keywords(api) == before
    finally:
        api.call("DELETE", f"/api/recipe/{id}/")
        for kind in KINDS:
            for new in ids(api, kind) - held[kind]:
                api.call("DELETE", f"/api/{kind}/{new}/")
    try:
        api.call("GET", f"/api/recipe/{id}/")
        gone = False
    except Failed:
        gone = True
    yield f"recipe {id} is deleted", gone
    yield "no keyword, food or unit it made is left", all(ids(api, kind) == held[kind] for kind in KINDS)


def main():
    results = list(checks())
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    passed = sum(ok for _, ok in results)
    print(f"{passed} of {len(results)}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
