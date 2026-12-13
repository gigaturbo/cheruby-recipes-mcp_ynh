The tools are running, reading and adding recipes as the Tandoor user
**__TANDOOR_USER__**. Give them to your MCP gateway in three steps.

1. **Read the token**, in the config panel under **MCP token**, or:

   ```bash
   sudo cheruby-recipes-mcp token
   ```

2. **Add the server to the gateway**: name `tandoor`, address
   `http://127.0.0.1:__PORT__/mcp`, Streamable HTTP, the token as Bearer.
   Keep the name `tandoor`: the recipe-tuner model knows the tools as
   `tandoor-search_recipes` and so on. If the gateway limits which loopback
   ports it may reach, allow __PORT__.

3. **Check**: the command lists seven tools and says Tandoor answers.

   ```bash
   sudo cheruby-recipes-mcp status
   ```

An assistant behind the gateway can now search your recipes: ask it for a
recipe you hold in Tandoor.
