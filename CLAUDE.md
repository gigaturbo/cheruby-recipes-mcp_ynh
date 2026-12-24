# CLAUDE.md

A YunoHost package for an MCP tool server that lets AI agents search, read
and add Tandoor recipes, and find recipes on the web, behind an MCP gateway on
the same server.

The host's own `CLAUDE.md` still applies, and its rules win: installing or
upgrading this app touches a running service, so ask first. Durable
constraints and this server's part of the manual checks are in the
`cheruby-recipes-mcp-kb` skill.

## Layout

- `app/`: the tool server and its command, Python 3.11, standard library
  only.
  - `move.py`, `mcp-tools.json`: the web moves and the seven tools' names
    and texts, which a model is trained on (see Tools).
  - `net.py`: what a fetch may reach, the one place that decides it,
    installed as urllib's opener so `move.py` goes through it unchanged.
  - `tandoor.py`: the four Tandoor tools, over Tandoor's API on loopback.
  - `server.py`: `/mcp`, the token guard, the argument checks and dispatch.
  - `cli.py`: `serve` for the unit; `status` and `token [--new]`, clients
    of the service's own `/mcp` with the token from `recipes.env` (so
    `sudo`).
- `conf/systemd.service`: the sandboxed unit. `conf/nftables.conf`: the
  app user reaches on loopback only DNS and Tandoor.
  `conf/cheruby-recipes-mcp`: the command's wrapper.
- `config_panel.toml`, `scripts/config`: the MCP token, the Tandoor user,
  and a New token button for each.
- `doc/mcp.md`: the tools, their arguments and how to connect.
  `doc/commands.md`: the command line. `doc/DESCRIPTION.md`,
  `POST_INSTALL.md` and `ADMIN.md`, which YunoHost shows itself, filled in
  with the app's settings: never a secret setting's placeholder.
- `manifest.toml`, `scripts/`: packaging format 2, helpers 2.1. Shared steps
  in `scripts/_common.sh`.
- `tests/checks.toml`: every check, its tier and the files it covers.
  `tests/check_server.py` runs the server against a stand-in Tandoor,
  `tests/check_units.py` reads the unit. `tests/live/` checks the
  installed app: its sandbox and tokens, and a recipe added to the live
  Tandoor, with what they share in `tests/live/_live.py`.
  `tests/manual.md`: the steps of each tier-4 check. `tests/tools/`: a copy
  of the app-testing skill's runner, which the check `tools` compares.

## Architecture

- **One unit, one user** `cheruby-recipes-mcp`, on loopback, port setting
  `port`. The MCP gateway reaches it there.
- **Code and secrets** in `/var/www/cheruby-recipes-mcp`, root-owned, group
  read-only: `app/` and `recipes.env` (root 600, read by systemd).
- **No state.** The `mcp_token`, `tandoor_user` and `tandoor_token`
  settings are everything; configure renders the env file from them. The
  Tandoor token is made in Tandoor's own database, through its management
  shell, as the user chosen at install.
- **Adding a recipe** goes through Tandoor's import of the zip
  `move.bundle()` makes, the same file a person uploads by hand.

## Commands

The checks run themselves: tier 1 before each commit, tier 2 before each
push (`.githooks/`). Tier 3 runs on the server after each install or
upgrade. By hand, from the repository root:

```bash
git config core.hooksPath .githooks          # once per clone
python3 tests/tools/checks.py status
python3 tests/tools/checks.py run --stale
python3 tests/tools/checks.py why <check>   # what made it due
python3 tests/tools/checks.py run live-tandoor --allow-disruptive
python3 tests/tools/checks.py pass <check> "<result line>"
```

On Windows, run them from WSL. Tier 3 needs passwordless sudo and Tandoor.
Tier 4 is done by hand from `tests/manual.md`.

Install and upgrade from the repository root:
`sudo yunohost app upgrade cheruby-recipes-mcp -f ./`.

## Tools

The tool names and descriptions in `app/mcp-tools.json`, and the text
`move.py` prints, are a trained model's prompt: a changed word is a new
prompt. This package is their source; the kb skill says where they are
copied and what a change owes.

## Web page

Any page this app grows (a status page, a settings page) follows the
`pokestyle-ui` skill, with a mascot and the app's own two colours.

## Packaging

The whole repository ships except `CLAUDE.md` and `BACKLOG.md`. Backup
holds `app/` and the unit; the secrets travel in the app settings. A
restore makes a new Tandoor token, since the removal deleted the old one
from Tandoor's database. The MCP token is kept.
