# BACKLOG

A YunoHost app on the homelab that lets agents on local models, through the
Whoopy gateway, search, read and add Tandoor recipes, and find recipes on the
web, as the recipe-tuner model was trained to.

## Categories

| Letter | Covers |
|---|---|
| `M` | The MCP tools and what they can reach |
| `P` | The packaging, the lifecycle scripts and the sandbox |

## Bugs

### B-M-1 · a slow site holds a fetch with no end

`open` `medium` `filed 2026-12-23`

urllib's 30 s timeout restarts at every read, so a site that sends a few
bytes now and then keeps the call open for as long as it likes, and one of
the four call slots with it.

**Fix:** a total deadline per response in `net.py`, about 30 s, after which
the read fails as a timeout does today.

## Features

### F-M-2 · update a recipe, the shopping list and the meal plan

`todo` `medium` `filed 2026-11-06`

The first Tandoor tool server only searches, reads and adds recipes. A new
tool is a new prompt: it is trained in recipe-tuner first, then added to
the `tandoor-recipe` skill's `mcp-tools.json` and copied here.

### F-P-1 · a first public version that stands alone

`todo` `medium` `filed 2026-12-18`

The repository is private and still leans on this server: the tool
descriptions name the `tandoor-recipe` skill, `app/mcp-tools.json` and
`app/move.py` are pinned copies of that skill, and `CLAUDE.md`, the tests
(`tests/live/gateway.py`, `check_pinned.py`) and the CI comment name Whoopy.
The user docs already speak of MCP clients only.

**Do**, before the repository goes public:

- **Stand alone:** the tool texts describe the compact format themselves,
  without naming the skill, and the package owns `mcp-tools.json` and
  `move.py` (the skill copies from it, or the pin goes). The texts are the
  trained prompt, so the change goes through recipe-tuner first, as in F-M-2.
- **No other project named:** the gateway check moves to Whoopy's own tests,
  and `CLAUDE.md`, `BACKLOG.md`, `CHANGELOG.md` and the workflow speak of MCP
  clients.
- **Check every file** against the author-data rule (no name, machine, path
  or address), then **rewrite the history**: commit messages and old file
  contents that name other projects or this server, before the first push to
  a public remote.
- **Cut the first public version** from that state, and switch the CI to
  every push (the TODO item on going public).

### F-M-3 · log the searches that come back empty

`todo` `small` `filed 2026-12-23`

`find_recipes` asks DuckDuckGo lite from the homelab, whose SearXNG got a
DuckDuckGo CAPTCHA 52 times in 7 days (cheruby-search-mcp's B-M-11). A
block prints the query headers with nothing under them, the same as a
query that found no recipe, so nothing shows how often it happens.

**Do:** in `server.py`, a journal line when every query of a `find_recipes`
call comes back empty. A few weeks of it decide F-M-4.

### F-M-4 · take the search results from SearXNG when it is there

`todo` `medium` `filed 2026-12-23` `needs: F-M-3`

Only if F-M-3 shows frequent blocks. The skill's `move.py` asks SearXNG for
the result addresses when the server sets its address, and DuckDuckGo lite
otherwise or when SearXNG answers nothing, so this server never needs
cheruby-search-mcp to work. The printed lines stay as they are: they come
from each page's own recipe data, not from the engine.

**Do:** the change in the `tandoor-recipe` skill first, then the pinned
copy here; `net.py` lets through SearXNG's loopback port alone.

## Tests

### T-M-4 · local-model clients add a recipe from a URL

`todo` `playtest` `filed 2026-11-06`

Waits on the tuned model (recipe-tuner F-M-2), imported in Ollama.

**Do:** with the tuned model, have Hermes Agent and Open WebUI 0.11.3
(External Tools, Streamable HTTP, Whoopy's `/mcp/tandoor`) each add one
recipe from a URL, then one from a dish name. **Pass:** both succeed; record
how each passes the Whoopy token and how close the result is to the house
rules. Delete the recipes after.

## Closed

- `T-P-1` done 2026-12-23 · on 0.1.0~ynh2 at `6909c51`, nothing to autoremove: backup, remove, restore; the MCP token kept, a new Tandoor token; `sandbox` 23 of 23, `mcp-token` 4 of 4, `live-tandoor` 8 of 8, `gateway` 8 of 8, with no panel action and no `whoopy mcp update`. The 2026-12-18 run had failed on B-P-5. Still by hand, as the tier-4 check `backup-restore`
- `B-P-5` fixed 2026-12-23 · a restore brought back the Tandoor token the removal deleted, so Tandoor answered 403; `restore` now makes a new one, as `install` does, and keeps the MCP token
- `B-P-1` fixed 2026-12-17 · the linter refused `style = "warning"` on `main.mcp.new_token`; the button is `danger`, the panel check passes
- `T-M-3` done 2026-12-13 · automated as the check `gateway`: through Whoopy, no key gets 401, a key lists the seven tools as `tandoor-<tool>` with the trained descriptions, a search reaches Tandoor, no wake
- `T-M-2` done 2026-12-13 · automated as the check `live-tandoor`: a test recipe added with a photo from Wikimedia through two redirects in 2 s, read back, found, its import keyword and new foods deleted with it
- `T-M-1` done 2026-12-13 · automated as the check `offline`: the server against a stand-in Tandoor, the recipe in the zip it imports equal to the skill's `native()` of the answer
- `F-M-1` closed 2026-12-13 · the seven tools on 0.1.0~ynh1, at Whoopy's `/mcp/tandoor` for every key; Python standard library with pinned copies of the skill's `move.py` and `mcp-tools.json`; `add_recipe` through Tandoor's own import of the skill's zip, not the recipe API (one code path with the hand upload, photo included); fetches IPv4 only, as IPv6 attempts hung 30 s each in the sandbox
