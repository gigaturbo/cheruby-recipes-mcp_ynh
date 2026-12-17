The tool server listens on `http://127.0.0.1:__PORT__/mcp`, for the MCP
gateway on this server only. It reads and adds recipes as the Tandoor user
**__TANDOOR_USER__**.

## Settings

The config panel holds them all.

- **MCP token**: the token the gateway presents. **New token** makes another
  and restarts the server; then update it on the `tandoor` server in the
  gateway.
- **Tandoor**: the user the recipes belong to, chosen at install. **New
  Tandoor token** renews the server's Tandoor token; nothing to paste
  anywhere.

## Commands

The address and the token, or a new token:

```bash
sudo cheruby-recipes-mcp token [--new]
```

The tools listed, and whether Tandoor answers:

```bash
sudo cheruby-recipes-mcp status
```

One line per tool call, with no token in it:

```bash
sudo journalctl -u cheruby-recipes-mcp
```

## Files

The code and `recipes.env`, the tokens (root only), are in
`__INSTALL_DIR__`. Change the tokens from the panel, not in the file: an
upgrade rewrites it from the settings.

## More

- [MCP tools](mcp.md): the seven tools, their arguments and limits
- [Commands](commands.md): every command and its options
