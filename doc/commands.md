# Commands

The `cheruby-recipes-mcp` command line, which calls the running tool server.
`status` needs the service up. Both need root to read the app's token,
hence `sudo`.

`status` and `token` accept `--json`, which prints the answer as JSON instead of
text.

| Exit code | Means |
|---|---|
| `0` | Done |
| `1` | Tandoor does not answer |
| `2` | Wrong usage, no `sudo`, `--new` failed, or the tool server does not answer |

## status

The version, the address, the tools the server lists, and whether Tandoor
answers a search.

```bash
sudo cheruby-recipes-mcp status [--json]
```

## token

The address and the token MCP clients present. `--new` makes another one, as
the config panel's **New token** button does, and restarts the tool server:
the old token stops working, and the apps that use the tools must be given
the new one.

```bash
sudo cheruby-recipes-mcp token [--new] [--json]
```

The Tandoor token has no command: the config panel's **New Tandoor token**
button renews it, and nothing needs to be pasted anywhere.

## serve

Serves the tools on loopback. The service runs this; it is not for a shell.
