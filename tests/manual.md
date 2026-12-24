# Manual checks

The tier-4 checks of `tests/checks.toml`: what a script cannot decide, done
by hand on a server with Tandoor and the app installed. Each section is
named after its check. After a pass, record it from the repository root:

```bash
python3 tests/tools/checks.py pass <check> "<result line>"
```

`python3 tests/tools/checks.py status` says which ones a change has made
due. Most start with an upgrade to the version under test, which restarts
the tool server: pick a quiet time.

## Working from a shell

- **The MCP token** is printed by `sudo cheruby-recipes-mcp token`, and
  `sudo cheruby-recipes-mcp status` says whether the server and Tandoor
  answer ([doc/commands.md](../doc/commands.md)).
- **Secrets never go on a command line**, where `sudo` logs them. Compare a
  fingerprint (`... | sha256sum | cut -c1-12`), and look for a secret in a
  log with `grep -cf <file holding it>`.
- **The tools with the token**: any MCP client, or a JSON-RPC `tools/call`
  posted to `http://127.0.0.1:<port>/mcp` with `Authorization: Bearer
  <token>` from a file, `port` being the app's setting.

## gateway · the tools as a client sees them

What it proves: an MCP client, or the gateway in front of the server, gets
the seven tools exactly as `app/mcp-tools.json` declares them, the text a
model is trained on.

1. Point the client or gateway at the server's `/mcp` with the MCP token.
2. List the tools without a token, then with it.
3. Call `search_recipes` with a word Tandoor holds.

**Pass:** without a token the request is refused (401); with it, the seven
tools come back with the names (under the client's prefix, if it adds one)
and descriptions of `app/mcp-tools.json`, word for word; the search lists
Tandoor recipes, or says none was found.

## clients (T-M-4) · a model adds a recipe from a URL and from a dish name

What it proves: a local model, in the clients it is used from, calls the
tools in order and adds a recipe that follows the house rules.

1. In each client, with the model the tools were written for, ask for a
   recipe from a URL, then for one from a dish name.
2. Read each answer's tool calls: `search_recipes` first, then the web
   tools, then `add_recipe`.
3. Open each recipe in Tandoor: its title, steps, units, variants, source
   credit and photo.
4. Delete the recipes.

**Pass:** both succeed in each client. Record how each client passes the
token and how close each recipe is to the rules.

## backup-restore (T-P-1) · backup and restore leave both tokens working

1. Run `apt-get -s autoremove` first: a remove triggers it. `apt-mark
   manual` what it would take, for the test, and `apt-mark auto` after.
2. Note a fingerprint of each token, never the token:
   `sudo yunohost app setting cheruby-recipes-mcp mcp_token | sha256sum | cut -c1-12`,
   the same for `tandoor_token`.
3. `sudo yunohost backup create --apps cheruby-recipes-mcp`, remove,
   restore.

**Pass:** the `mcp_token` fingerprint is the same and the `tandoor_token`
one different (the removal deleted the old one from Tandoor); the checks
`sandbox` and `mcp-token` pass with no panel action; and the `gateway`
check passes with the old MCP token.

## package-check · the lifecycle in CI

What it proves: install, backup and restore, and upgrade, in YunoHost's own
`package_check`, on a throwaway arm64 container where `tests.toml` installs
Tandoor first.

1. Run the `package_check` workflow (`gh workflow run package_check`), or
   push a change to a file it covers.
2. Read the result, the linter's errors included.

**Pass:** every test but the linter's passes. Record it with
`python3 tests/tools/checks.py ci package-check`, which reads the run and
refuses when a covered file changed since the commit it tested.

## docs · the docs say what the package does

1. `python3 tests/tools/checks.py why docs` lists what changed since the
   last pass.
2. Read each change, then every page of `README.md` and `doc/` that speaks
   of it: the install questions, the panel, the commands and the tools.

**Pass:** no page says something the package no longer does, and nothing a
user meets goes unexplained.
