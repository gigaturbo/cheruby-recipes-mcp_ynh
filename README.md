# Cheruby Recipes for YunoHost

MCP tools that let AI agents search, read and add recipes in a Tandoor on the
same server, and find recipes on the web. Meant to sit behind an MCP gateway
on the same server, which holds the token and hands the tools to its own
clients.

Not yet usable: the first release is in progress.

## Features

- **Tandoor recipes**: search, read, list keywords, and add a recipe with its
  photo.
- **Recipes on the web**: find recipe pages, read one, and pick the best.
- **Public pages only**: the web tools refuse this server and the local
  network, checked at every redirect.
- **A token of its own**, separate from Tandoor's.

## License

MIT, see [LICENSE](LICENSE).
