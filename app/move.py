"""Run one move of the recipe tools and print what it returns.

    python move.py '{"search": ["pâtes bolognaise", "tiramisu"]}'
    python move.py '{"read": "https://www.example.com/tiramisu"}'
    python move.py '{"pick": ["https://...", "https://..."]}'
    python move.py '{"pack": {"name": "Tiramisu", ...}}'

search: per query, up to six recipe pages found on DuckDuckGo, each with its
rating, review count, total time, ingredient count, photo, ingredients and URL.
read: the page's text, one block per line, without the readers' comments; a
page the site refuses (403, 429) is read from its Wayback Machine copy.
pick: the text of each page picked, under a `## <url>` line.
pack: the zip of each recipe of the answer, written in the current folder,
with its path and contents; or SKIP, CHOOSE and NO IMAGE lines.

The MCP server runs this file: the web tools through run(), search_recipes
through listing(), get_recipe as json.dumps(compact(recipe), ensure_ascii=False),
and add_recipe imports what bundle() makes. A model is trained on the text it
prints, page text and search lines included: a change to it is a new prompt.
Standard library only.
"""
import bisect, concurrent.futures, html, io, json, os, re, sys, urllib.parse, urllib.request, zipfile

MAX_CHARS = 20000
MIN_TEXT = 700  # just under the shortest page text the model was trained on, header lines aside
# An honest name: recipe sites refuse a bare "Mozilla/5.0" more often, Dotdash Meredith's with a 402.
AGENT = "tandoor-recipe-import/1.0"

def get(url, timeout=30):
    """The page as text, decoded by its BOM, else its header's charset, else its <meta>'s, else UTF-8."""
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        data, charset = response.read(), response.headers.get_content_charset()
    meta = re.search(rb"<meta[^>]{0,500}charset=[\"']?([\w-]+)", data, re.I)  # bounded: an unclosed tag must not scan the page
    boms = ((b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"))
    charset = next((name for bom, name in boms if data.startswith(bom)), None) or charset or (meta and meta.group(1).decode()) or "utf-8"
    # Browsers read these labels as windows-1252, which is what the sites using them mostly write.
    if charset.lower() in ("iso-8859-1", "latin-1", "latin1", "us-ascii", "ascii"):
        charset = "cp1252"
    try:
        return data.decode(charset, "ignore")
    except LookupError:
        return data.decode("utf-8", "ignore")

# Pictures some sites serve in place of a recipe photo: the same file on every page.
PLACEHOLDER = re.compile(r"recette-de-cuisine\.jpg|placeholder-img|/default/default[-.]|il-cucchiaio-dargento|"
                         r"default-recipe-picture|no-photo-recette|/recipe-type/|/no-img")

def og_image(page):
    """The page's og:image, or None when it is missing or a site-wide placeholder."""
    tag = re.search(r"<meta[^>]*og:image[\"'][^>]*>", page)
    found = tag and re.search(r"content=[\"']([^\"']+)", tag.group(0))
    url = html.unescape(found.group(1)) if found else None
    return None if url and PLACEHOLDER.search(url) else url

def clean(page):
    """The page's text; its photo, then the yield and ingredients of its data lead it, since some sites fill them in by script."""
    photo = og_image(page) or "aucune"
    found = re.search(r'"recipeYield"\s*:\s*(\[[^\]]*\]|"[^"]*"|\d+)', page)
    servings = json.loads(found.group(1), strict=False) if found else ""
    servings = ", ".join(map(str, servings)) if isinstance(servings, list) else str(servings).strip()
    found = re.search(r'"recipeIngredient"\s*:\s*(\[(?:[^\]"]|"(?:[^"\\]|\\.)*")*\])', page)
    ingredients = json.loads(found.group(1), strict=False) if found else []
    ingredients = " ; ".join(filter(None, (" ".join(html.unescape(str(i)).split()) for i in ingredients)))
    # A hidden block runs from its opening tag to the next closing tag of its name; an unclosed one stays.
    # Never a lazy regex here: it rescans the rest of the page for every unclosed tag.
    hidden = "script|style|noscript|svg|nav|header|footer|aside|form|iframe"
    ends = {}
    for tag in re.finditer(rf"(?i)</({hidden})>", page):
        ends.setdefault(tag.group(1).lower(), []).append(tag.start())
    kept, pos = [], 0
    for tag in re.finditer(rf"(?i)<({hidden})\b", page):
        starts = ends.get(tag.group(1).lower(), [])
        i = bisect.bisect_left(starts, tag.end())
        if tag.start() < pos or i == len(starts):
            continue
        kept += [page[pos:tag.start()], " "]
        pos = starts[i] + len(tag.group(1)) + 3
    page = "".join(kept) + page[pos:]
    page = re.sub(r"(?i)<(br|/p|/li|/h\d|/div|/tr|/dt|/dd)\b[^>]*>", "\n", page)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    text = re.sub(r"[ \t\r\f\v\xa0]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text).strip()
    text = re.split(r"(?im)^(?:leave a (?:reply|comment)|reader interactions|laisser un commentaire)\b", text)[0]
    if ingredients:
        text = f"recipeIngredient: {ingredients}\n{text}"
    if servings:
        text = f"recipeYield: {servings}\n{text}"
    return f"photo: {photo}\n{text}"[:MAX_CHARS]

def read(url):
    page = refused = None
    try:
        page = get(url)
    except Exception as e:
        refused = e
    if getattr(refused, "code", None) in (403, 429):
        # A refused page is read from its last Wayback Machine copy the site served whole: the archive's own
        # copies of a refusing site are often refusals too. The raw copy (id_) has no archive toolbar, and is
        # printed as any page, without its date, which the model was never shown.
        query = urllib.parse.urlencode({"url": url, "filter": "statuscode:200", "limit": -1, "fl": "timestamp"})
        try:
            stamp = get("https://web.archive.org/cdx/search/cdx?" + query, 20).strip()
            if stamp.isdigit():
                page = get(f"https://web.archive.org/web/{stamp}id_/{url}")
        except Exception:
            pass
    if page is None:
        return f"ERREUR : page inaccessible ({refused})"
    try:
        text = clean(page)
    except Exception as e:
        return f"ERREUR : page inaccessible ({e})"
    # A bot check or a page built by script leaves the header lines and a few words.
    body = re.sub(r"\A(?:(?:photo|recipeYield|recipeIngredient): [^\n]*\n)+", "", text)
    return text if len(body) >= MIN_TEXT else "ERREUR : page sans texte"

def recipe(url):
    """The page's schema.org Recipe object, or None."""
    try:
        page = get(url, 20)
    except Exception:
        return None
    for block in re.findall(r"(?is)<script[^>]*ld\+json[^>]*>(.*?)</script>", page):
        try:
            stack = [json.loads(block, strict=False)]
        except ValueError:
            continue
        while stack:
            node = stack.pop()
            if isinstance(node, list):
                stack += node
            elif isinstance(node, dict):
                kind = node.get("@type")
                if kind == "Recipe" or isinstance(kind, list) and "Recipe" in kind:
                    return node
                stack += node.get("@graph", [])

def candidates(query):
    q = query if "recette" in query.lower() else query + " recette"
    try:
        found = get("https://lite.duckduckgo.com/lite/?" + urllib.parse.urlencode({"q": q}), 20)
    except Exception:
        return []
    urls = list(dict.fromkeys(urllib.parse.unquote(u) for u in re.findall(r"uddg=([^&\"]+)", found)))[:10]
    with concurrent.futures.ThreadPoolExecutor(10) as pool:
        return [(u, r) for u, r in zip(urls, pool.map(recipe, urls)) if r][:6]

def search(queries):
    with concurrent.futures.ThreadPoolExecutor(len(queries)) as pool:
        results = list(pool.map(candidates, queries))
    lines = []
    for query, found in zip(queries, results):
        lines.append(f"## {query}")
        for n, (url, r) in enumerate(found, 1):
            rating = r.get("aggregateRating") if isinstance(r.get("aggregateRating"), dict) else {}
            votes = rating.get("ratingCount") or rating.get("reviewCount") or 0
            time = sum(int(v) * (60 if u == "H" else 1) for v, u in re.findall(r"(\d+)([HM])", str(r.get("totalTime", ""))))
            image = r.get("image")
            image = image[0] if isinstance(image, list) and image else image
            image = image.get("url") if isinstance(image, dict) else image
            image = None if not image or PLACEHOLDER.search(str(image)) else urllib.parse.urljoin(url, html.unescape(str(image)))
            ingredients = " ; ".join(html.unescape(str(i)).strip() for i in r.get("recipeIngredient") or [])
            lines.append(f"{n}. {html.unescape(str(r.get('name', '?')))} | {urllib.parse.urlparse(url).netloc.removeprefix('www.')}"
                         f" | note {rating.get('ratingValue', '?')} ({votes} avis) | {time or '?'} min"
                         f" | {len(r.get('recipeIngredient') or [])} ingrédients | photo {image or 'aucune'}"
                         f"\n   {ingredients[:300] or 'ingrédients inconnus'}\n   {url}")
    return "\n".join(lines)

def native(R):
    """Tandoor's recipe.json for a compact recipe without its image."""
    steps = []
    for i, (name, minutes, ingredients, actions) in enumerate(R["steps"]):
        steps.append({
            "name": name, "time": minutes, "order": i,
            "instruction": "\n\n".join(f"{n}. {a}" if len(actions) > 1 else a for n, a in enumerate(actions, 1)),
            "show_as_header": True, "show_ingredients_table": bool(ingredients),
            "ingredients": [{
                "food": {"name": food, "plural_name": None, "ignore_shopping": food == "Eau", "supermarket_category": None},
                "unit": {"name": unit, "plural_name": None, "description": None} if unit else None,
                "amount": amount, "note": note, "order": j, "is_header": False, "no_amount": not amount,
            } for j, (amount, unit, food, note) in enumerate(ingredients)],
        })
    return dict(R, keywords=[{"name": k} for k in R["keywords"]], steps=steps, internal=True, nutrition=None)

def compact(recipe):
    """The compact recipe of a Tandoor recipe, as its API or native() gives it: what get_recipe prints, as JSON."""
    def number(x):
        return int(x) if isinstance(x, float) and x.is_integer() else x
    steps = []
    for s in sorted(recipe["steps"], key=lambda s: s.get("order", 0)):
        blocks = [b for b in (s.get("instruction") or "").split("\n\n") if b]
        numbered = len(blocks) > 1 and all(re.match(rf"{n}\. ", b) for n, b in enumerate(blocks, 1))
        ingredients = [[number(i["amount"]), (i.get("unit") or {}).get("name"), i["food"]["name"], i.get("note") or ""]
                       for i in sorted(s["ingredients"], key=lambda i: i.get("order", 0)) if not i.get("is_header")]
        steps.append([s["name"], s["time"], ingredients, [b.split(". ", 1)[1] for b in blocks] if numbered else blocks])
    R = {"name": recipe["name"], "description": recipe.get("description") or ""}
    if recipe.get("source_url"):
        R["source_url"] = recipe["source_url"]
    R.update({k: number(recipe.get(k, 0)) for k in ("servings", "servings_text", "working_time", "waiting_time")})
    R["keywords"] = [k.get("label") or k["name"] for k in recipe["keywords"]]
    R["steps"] = steps
    return R

def listing(results):
    """What search_recipes prints for Tandoor's search results: a line per recipe with its id, name and keywords."""
    if not results:
        return "Aucune recette trouvée dans Tandoor."
    return "\n".join(f"{r['id']}. {r['name']} | " + ", ".join(k.get("label") or k["name"] for k in r["keywords"])
                     for r in results)

def bundle(R):
    """One recipe of the answer as the zip Tandoor imports, and a NO IMAGE line or "".

    The photo is R's image (a URL or a file), else its original file when it has no
    page, else its page's. Takes image and original out of R. A file path is read:
    a caller taking answers from elsewhere must refuse one first.
    """
    src, image, ext, note = R.pop("image", ""), b"", "jpg", ""
    original = R.pop("original", "")
    try:
        if not src and original and "source_url" not in R:
            src = original
        if not src:
            src = og_image(get(R["source_url"])) or ""
            if not src:
                raise ValueError("la page n'a pas de photo")
        if src.startswith("http"):
            image = urllib.request.urlopen(urllib.request.Request(src, headers={"User-Agent": AGENT}),
                                           timeout=30).read()
        else:
            image = open(src, "rb").read()
        ext = src.rsplit(".", 1)[-1].split("?")[0].lower()
        ext = ext if ext in ("jpg", "jpeg", "png", "gif", "webp") else "jpg"
    except Exception as e:
        note = f"NO IMAGE: {R['name']} {e!r}"

    inner = io.BytesIO()
    # Tandoor imports the first file named image.*; the original goes in under another name.
    with zipfile.ZipFile(inner, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("recipe.json", json.dumps(native(R), ensure_ascii=False, indent=2))
        if image:
            z.writestr("image." + ext, image)
        if original and original != src:
            z.write(original, "original." + original.rsplit(".", 1)[-1].lower())
    outer = io.BytesIO()
    with zipfile.ZipFile(outer, "w") as z:
        z.writestr("1.zip", inner.getvalue())
    return outer.getvalue(), note

def pack(answer):
    """Write one Tandoor zip per recipe of the answer into the current folder, and say what each holds."""
    lines = []
    if isinstance(answer, dict) and "skip" in answer:
        lines.append(f"SKIP: {answer['skip']}")
    if isinstance(answer, dict) and "choose" in answer:
        lines.append("CHOOSE: " + ", ".join(answer["choose"]) + " | CUT: " + (", ".join(answer.get("cut", [])) or "none"))
    recipes = answer if isinstance(answer, list) else [] if {"skip", "choose"} & set(answer) else [answer]

    for R in recipes:
        data, note = bundle(R)
        if note:
            lines.append(note)
        out = re.sub(r"\W+", "-", R["name"].lower()).strip("-") + ".zip"
        with open(out, "wb") as f:
            f.write(data)
        files = zipfile.ZipFile(io.BytesIO(zipfile.ZipFile(out).read("1.zip"))).namelist()
        lines.append(f"{os.path.abspath(out)} {files}")
    return "\n".join(lines)

def run(move):
    """What the move prints, for a move {"search": [...]}, {"read": url}, {"pick": [...]} or {"pack": answer}."""
    (kind, value), = move.items()
    if kind == "search":
        return search(value)
    if kind == "read":
        return read(value)
    if kind == "pick":
        return "\n".join(f"## {url}\n{read(url)}" for url in value)
    if kind == "pack":
        return pack(value)
    return f"ERREUR : coup inconnu {kind!r}, attendu search, read, pick ou pack"

if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(run(json.loads(sys.argv[1])))
