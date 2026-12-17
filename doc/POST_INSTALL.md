The tools are running, reading and adding recipes as the Tandoor user
**__TANDOOR_USER__**. Give them to your MCP client in three steps.

1. **Read the token**, in the config panel under **MCP token**, or:

   ```bash
   sudo cheruby-recipes-mcp token
   ```

2. **Add the server to the MCP client**: name `tandoor`, address
   `http://127.0.0.1:__PORT__/mcp`, Streamable HTTP, the token as Bearer.
   Keep the name `tandoor`: a client that prefixes each tool with its
   server's name then shows `tandoor-search_recipes` and so on, the names a
   model trained on these tools knows. If the client limits which loopback
   ports it may reach, allow __PORT__.

3. **Check**: the command lists seven tools and says Tandoor answers.

   ```bash
   sudo cheruby-recipes-mcp status
   ```

An assistant using that client can now search your recipes: ask it for a
recipe you hold in Tandoor.
