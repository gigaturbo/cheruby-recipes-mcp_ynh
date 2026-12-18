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

### B-P-5 · a restore brings back a Tandoor token the removal deleted

`open` `high` `filed 2026-12-18`

`remove` deletes the app's token in Tandoor, and `restore` puts the old value back in the settings without making a new one, so the restored app gets 403 from Tandoor: `status` says "Tandoor a répondu 403" and `search_recipes` is refused until the panel's New Tandoor token is pressed. CI's `package_check` does not catch it, since it never calls Tandoor after the restore.

**Fix:** have `restore` check the restored token against Tandoor and make a new one with `recipes_new_tandoor_token` when Tandoor refuses it (or always), and have the `backup-restore` check call Tandoor after the restore.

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

## Tests

### T-P-1 · backup and restore keep both tokens

`todo` `playtest` `filed 2026-12-17`

Never run: the package has a backup and a restore, and no check covers them.

The mechanics now run in CI: `package_check` passed backup, remove and restore on a fresh install, Tandoor included, 2026-12-17 at `2184a44`. This test stays for the live app's own tokens, to be turned into a tier-3 disruptive check run at night.

**Do:** the recipe in `cheruby-recipes-mcp-kb`, as the check `backup-restore`.

2026-12-18 at `9decd5b`, on 0.1.0~ynh1, nothing to autoremove: backup, remove, restore; both token fingerprints the same, but Tandoor refused the restored Tandoor token (403), so `sandbox` failed 22 of 23 and `mcp-token` 3 of 4 (B-P-5). After the panel's New Tandoor token, `sandbox` 23 of 23, `mcp-token` 4 of 4 and `gateway` 8 of 8 with no `whoopy mcp update`.

### T-M-4 · local-model clients add a recipe from a URL

`todo` `playtest` `filed 2026-11-06`

Waits on the tuned model (recipe-tuner F-M-2), imported in Ollama.

**Do:** with the tuned model, have Hermes Agent and Open WebUI 0.11.3
(External Tools, Streamable HTTP, Whoopy's `/mcp/tandoor`) each add one
recipe from a URL, then one from a dish name. **Pass:** both succeed; record
how each passes the Whoopy token and how close the result is to the house
rules. Delete the recipes after.

## Closed

- `B-P-1` fixed 2026-12-17 · the linter refused `style = "warning"` on `main.mcp.new_token`; the button is `danger`, the panel check passes
- `T-M-3` done 2026-12-13 · automated as the check `gateway`: through Whoopy, no key gets 401, a key lists the seven tools as `tandoor-<tool>` with the trained descriptions, a search reaches Tandoor, no wake
- `T-M-2` done 2026-12-13 · automated as the check `live-tandoor`: a test recipe added with a photo from Wikimedia through two redirects in 2 s, read back, found, its import keyword and new foods deleted with it
- `T-M-1` done 2026-12-13 · automated as the check `offline`: the server against a stand-in Tandoor, the recipe in the zip it imports equal to the skill's `native()` of the answer
- `F-M-1` closed 2026-12-13 · the seven tools on 0.1.0~ynh1, at Whoopy's `/mcp/tandoor` for every key; Python standard library with pinned copies of the skill's `move.py` and `mcp-tools.json`; `add_recipe` through Tandoor's own import of the skill's zip, not the recipe API (one code path with the hand upload, photo included); fetches IPv4 only, as IPv6 attempts hung 30 s each in the sandbox
