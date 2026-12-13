# Cheruby Recipes for YunoHost

MCP tools that let AI agents search, read and add recipes in a Tandoor on the
same server, and find recipes on the web. Meant to sit behind an MCP gateway
on the same server, which holds the token and hands the tools to its own
clients.

The tools, their descriptions and their answers are the ones the
recipe-tuner model is trained on, so a model tuned there uses them as it
learned.

## Features

- **Tandoor recipes**: search them, read one in a compact format, list the
  keywords, and add recipes with their photo.
- **Recipes on the web**: find recipe pages with their rating, time and
  ingredients, read one, and pick the ones to write up.
- **Photos from the web**: a recipe's photo is the one on its page, or any
  public image address the model gives.
- **Public pages only**: the web tools refuse this server, the local network
  and IPv6, checked on the address actually connected to, so at every
  redirect too.
- **Sandboxed**: the service is refused the local network by systemd, sees
  nothing of the other apps' files, and reaches on this server only DNS and
  Tandoor.
- **Python standard library only**: nothing downloaded at install, nothing
  to update but the app.
- **Two tokens of its own**: one the gateway presents, one for Tandoor's
  API. Both are shown or renewed from the config panel, and never written to
  a log.

## Install

Needs YunoHost 12.1 or later and Tandoor Recipes installed on the same
server. The install asks which user the recipes are read and added as: that
user must have signed in to Tandoor once. From the repository root:

```bash
sudo yunohost app install ./
sudo cheruby-recipes-mcp token
```

The last command shows the address and the token to give the gateway: add
them there as an MCP server named `tandoor`, over Streamable HTTP, with the
token as Bearer.

To upgrade:

```bash
sudo yunohost app upgrade cheruby-recipes-mcp -f ./
```

## Usage

```bash
sudo cheruby-recipes-mcp status
sudo cheruby-recipes-mcp token --new
```

The tools themselves are for an AI agent, through the gateway.

## Documentation

- [After the install](doc/POST_INSTALL.md): from the install to a first
  search through the gateway
- [Administration](doc/ADMIN.md): the settings, the everyday commands, the
  files
- [MCP tools](doc/mcp.md): connecting, the seven tools, their arguments and
  limits
- [Commands](doc/commands.md): every `cheruby-recipes-mcp` command

## Latest release

**0.1.0~ynh1** (2026-12-13). See the [changelog](CHANGELOG.md) for what changed.

## License

MIT, see [LICENSE](LICENSE).
