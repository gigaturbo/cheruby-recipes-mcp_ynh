# Changelog

## 0.1.0~ynh3 (2026-12-23)

- [x] **FIX** a site sending its page a byte at a time can no longer hold a web tool past 30 s

## 0.1.0~ynh2 (2026-12-23)

- [x] **FIX** a restore makes a new Tandoor token, so the restored app is no longer refused by Tandoor

## 0.1.0~ynh1 (2026-12-13)

- [x] **FEAT** search_recipes, get_recipe and list_keywords read Tandoor
- [x] **FEAT** add_recipe adds recipes in the tandoor-recipe skill's compact format, with their photo, through Tandoor's own import
- [x] **FEAT** find_recipes, read_page and pick_recipes find and read recipe pages on the web
- [x] **FEAT** the web tools and the photo download refuse loopback, the local network and IPv6, on the address actually connected to
- [x] **FEAT** a token of its own for the gateway and one for Tandoor, each renewed from the config panel
- [x] **FEAT** `cheruby-recipes-mcp status` and `token [--new]`
- [x] **PKG** a sandboxed service that reaches on this server only DNS and Tandoor
- [x] **DOC** the steps after the install, and a short manual on the app's page in the webadmin
