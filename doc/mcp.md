# MCP tools

The tools an AI assistant may call through the app's MCP server, and what they will not do.

## Connecting

The server listens on `http://127.0.0.1:<port>/mcp`, Streamable HTTP and
stateless, on this server only. Every request carries
`Authorization: Bearer <token>`; without it, or with an `Origin` header as a
browser page sends, the answer is 401.

```bash
sudo cheruby-recipes-mcp token          # the address and the token
sudo cheruby-recipes-mcp token --new    # another token; the old one stops working
```

The webadmin's config panel shows the same, with a **New token** button.

Clients do not connect here. An MCP gateway on the same server holds the
token and publishes the tools to its own clients, each with its own key: add
the address above there as an MCP server over Streamable HTTP, the token as
Bearer. After a new token, update it on that server in the gateway rather
than removing and re-adding the server, which may drop the grants given to it.

Register it in the gateway under the name `tandoor`. A gateway such as
LiteLLM prefixes each tool with the server's name, and the recipe-tuner
model was trained on those names: `tandoor-search_recipes`,
`tandoor-add_recipe` and so on.

The tools speak French, as the model was trained to.

## What the tools cannot do

- **No private page.** `find_recipes`, `read_page`, `pick_recipes` and a
  recipe's photo refuse any address on loopback, the local network or any
  other non-public range, checked on the address actually connected to, so
  at every redirect too. IPv4 only.
- **No photo from the chat.** A photo sent to the assistant, such as a
  cookbook page, cannot reach the server: a recipe read from it is added
  without a photo, unless the model gives a public image address.
- **Adds, never changes.** No tool edits or deletes a Tandoor recipe. A
  recipe whose name is already in Tandoor is added again beside it: the
  model is trained to check first with `search_recipes`.
- **Bounded.** 5 queries or pages per call, 2,000 characters per address,
  10 recipes per `add_recipe`, 20 MB per page or photo, 1 MB per request, 4
  calls at once. An import Tandoor has not finished after 90 s is left
  running, and the answer says so.
- **Text is data.** What the web tools return comes from the web.

## search_recipes

Searches the recipes already in Tandoor, by name and keyword. Returns at most
8, one per line: `<id>. <name> | <keywords>`.

| Argument | Default | Effect |
|---|---|---|
| `query` | required | The dish or the words looked for, 1 to 200 characters |

## get_recipe

One Tandoor recipe in the compact format of the `tandoor-recipe` skill, as
JSON: name, description, source, servings, times, keywords, and its steps
with their ingredients.

| Argument | Default | Effect |
|---|---|---|
| `id` | required | The recipe's id in Tandoor, as `search_recipes` gives it |

## list_keywords

Every Tandoor keyword, one per line, in alphabetical order.

## add_recipe

Adds each recipe to Tandoor, in the compact format, and answers one line per
recipe with its address in Tandoor. The recipe's photo is the public address
in its `image` field, or the one on its source page when it has none.
Tandoor's own import does the work, so the recipe gets its keywords, units
and foods as an upload of the skill's zip would.

Two entries add nothing and only answer: `{"skip": reason}` says why a
recipe is not added, and `{"choose": [titles], "cut": [titles]}` asks which
recipes of a photo to add, and which are cut off.

| Argument | Default | Effect |
|---|---|---|
| `recipes` | required | 1 to 10 entries |

## find_recipes

Searches the web for recipe pages on DuckDuckGo, one query per recipe wanted. For each
query, up to six pages, numbered, each with its title, site, rating and
number of reviews, total time, number of ingredients, photo, ingredients and
address.

| Argument | Default | Effect |
|---|---|---|
| `queries` | required | 1 to 5 queries |

## read_page

One recipe page's text, one block per line, without the readers' comments.
It opens with the page's photo (or "aucune"), then the servings and
ingredients of its structured data. Cut at 20,000 characters.

| Argument | Default | Effect |
|---|---|---|
| `url` | required | The page's address, `http://` or `https://` |

## pick_recipes

Keeps these pages to write their recipes: the text of each, as `read_page`
gives it, under a line `## <url>`.

| Argument | Default | Effect |
|---|---|---|
| `urls` | required | 1 to 5 addresses |
