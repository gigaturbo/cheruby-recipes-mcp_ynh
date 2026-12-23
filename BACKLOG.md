# BACKLOG

A YunoHost app that lets agents on local models, through an MCP gateway,
search, read and add Tandoor recipes, and find recipes on the web, as a model
trained on these tools calls them.

## Categories

| Letter | Covers |
|---|---|
| `M` | The MCP tools and what they can reach |
| `P` | The packaging, the lifecycle scripts and the sandbox |

## Features

### F-M-2 · update a recipe in Tandoor

`todo` `medium` `filed 2026-11-06` `target: recipes-v2`

The first Tandoor tool server only searches, reads and adds recipes, so
fixing a recipe or bringing an old one to the house rules leaves a
duplicate. A new tool is a new prompt: the model is trained on it first,
with its second version, then it is added to `app/mcp-tools.json`.

The shopping list and the meal plan are left out: they need no house rule,
so a model needs no training to drive them. If they come, they go to a
server of their own, which keeps the trained prompt unchanged.

### F-M-3 · log the searches that come back empty

`todo` `small` `filed 2026-12-23`

`find_recipes` asks DuckDuckGo lite, which answers a server it sees too
often with a CAPTCHA (frequent on the server this runs on, see the kb). A
block prints the query headers with nothing under them, the same as a
query that found no recipe, so nothing shows how often it happens.

**Do:** in `server.py`, a journal line when every query of a `find_recipes`
call comes back empty. A few weeks of it decide F-M-4.

### F-M-4 · take the search results from a local SearXNG when there is one

`todo` `medium` `filed 2026-12-23` `needs: F-M-3`

Only if F-M-3 shows frequent blocks. `move.py` asks SearXNG for
the result addresses when the server sets its address, and DuckDuckGo lite
otherwise or when SearXNG answers nothing, so the tools never need
SearXNG to work. The printed lines stay as they are: they come
from each page's own recipe data, not from the engine.

**Do:** in `app/move.py`, with SearXNG's address as an app setting;
`net.py` lets through SearXNG's loopback port alone.

## Tests

### T-M-4 · local-model clients add a recipe from a URL

`todo` `playtest` `filed 2026-11-06`

Waits on the model trained on these tools.

**Do:** the check `clients` of `tests/manual.md` (this server's clients are
in the kb): with the trained model, have each client add one recipe from a
URL, then one from a dish name. **Pass:** both succeed; record how each
passes the token and how close the result is to the house rules. Delete the
recipes after.

## Closed

- `F-P-1` done 2026-12-23 · 0.2.0~ynh1 stands alone: the tool texts spell out the compact format, the package is the source of `move.py` and `mcp-tools.json` (the skill copies them), the checks runner in `tests/tools/`, the tier-4 steps in `tests/manual.md` and this server's part in the kb, `gateway` a tier-4 check run from the kb, `pinned` gone, no private project or author data in the tree; history kept, as no commit holds author data; CI on each covered push
- `B-M-1` fixed 2026-12-23 · urllib's timeout restarted at every read, so a site trickling bytes held a call slot indefinitely; `net.py` ends each response 30 s after it began, as a timeout
- `T-P-1` done 2026-12-23 · on 0.1.0~ynh2 at `6909c51`, nothing to autoremove: backup, remove, restore; the MCP token kept, a new Tandoor token; `sandbox` 23 of 23, `mcp-token` 4 of 4, `live-tandoor` 8 of 8, `gateway` 8 of 8, with no panel action and no gateway update. The 2026-12-18 run had failed on B-P-5. Still by hand, as the tier-4 check `backup-restore`
- `B-P-5` fixed 2026-12-23 · a restore brought back the Tandoor token the removal deleted, so Tandoor answered 403; `restore` now makes a new one, as `install` does, and keeps the MCP token
- `B-P-1` fixed 2026-12-17 · the linter refused `style = "warning"` on `main.mcp.new_token`; the button is `danger`, the panel check passes
- `T-M-3` done 2026-12-13 · automated as the check `gateway`: through the gateway, no key gets 401, a key lists the seven tools as `tandoor-<tool>` with the trained descriptions, a search reaches Tandoor, no wake
- `T-M-2` done 2026-12-13 · automated as the check `live-tandoor`: a test recipe added with a photo from Wikimedia through two redirects in 2 s, read back, found, its import keyword and new foods deleted with it
- `T-M-1` done 2026-12-13 · automated as the check `offline`: the server against a stand-in Tandoor, the recipe in the zip it imports equal to `move.native()` of the answer
- `F-M-1` closed 2026-12-13 · the seven tools on 0.1.0~ynh1, behind the MCP gateway for every key; Python standard library, the web moves in `move.py`; `add_recipe` through Tandoor's own import of a recipe zip, not the recipe API (one code path with a hand upload, photo included); fetches IPv4 only, as IPv6 attempts hung 30 s each in the sandbox
