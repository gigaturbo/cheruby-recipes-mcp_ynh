# CLAUDE.md

A YunoHost package for an MCP tool server that lets AI agents search, read
and add Tandoor recipes, and find recipes on the web, behind an MCP gateway on
the same server (Whoopy).

The host's own `CLAUDE.md` still applies, and its rules win: installing or
upgrading this app touches a running service, and anything written to the
live Tandoor needs the author's go-ahead, so ask first.

## Layout

Nothing built yet. The plan is F-M-1 in `BACKLOG.md`. The sibling packages
`cheruby-search-mcp_ynh` and `cheruby-docs-mcp_ynh` set the shape to follow.

## Tools

The tool names, descriptions and compact recipe format are the
`tandoor-recipe` skill's (`references/mcp-tools.json`, `scripts/move.py`),
which the recipe-tuner model is trained on. Keep them in step with it.

## Web page

Any page this app grows (a status page, a settings page) follows the
`pokestyle-ui` skill, with a mascot and the app's own two colours.

## Packaging

The whole repository ships except `CLAUDE.md` and `BACKLOG.md`.
