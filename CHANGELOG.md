# Changelog

## 0.3.0~ynh1 (2026-12-23)

- [x] **FEAT** read_page and pick_recipes read a page the site refuses from its last whole copy in the Wayback Machine
- [x] **FIX** the web tools read the recipe sites that refuse a bare `Mozilla/5.0`, Allrecipes among them, under an honest name
- [x] **FEAT** the journal marks a find_recipes call that found nothing as `empty`

## 0.2.0~ynh1 (2026-12-23)

- [x] **FEAT** add_recipe and get_recipe describe the compact recipe format themselves
- [x] **TEST** `tests/manual.md` gives the steps of every manual check, and the checks runner ships in `tests/tools/`
- [x] **PKG** package_check runs on each push that changes the package

## 0.1.0~ynh3 (2026-12-23)

- [x] **FIX** a site sending its page a byte at a time can no longer hold a web tool past 30 s

## 0.1.0~ynh2 (2026-12-23)

- [x] **FIX** a restore makes a new Tandoor token, so the restored app is no longer refused by Tandoor

## 0.1.0~ynh1 (2026-12-13)

- [x] **FEAT** search_recipes, get_recipe and list_keywords read Tandoor
- [x] **FEAT** add_recipe adds recipes in a compact format, with their photo, through Tandoor's own import
- [x] **FEAT** find_recipes, read_page and pick_recipes find and read recipe pages on the web
- [x] **FEAT** the web tools and the photo download refuse loopback, the local network and IPv6, on the address actually connected to
- [x] **FEAT** a token of its own for the gateway and one for Tandoor, each renewed from the config panel
- [x] **FEAT** `cheruby-recipes-mcp status` and `token [--new]`
- [x] **PKG** a sandboxed service that reaches on this server only DNS and Tandoor
- [x] **DOC** the steps after the install, and a short manual on the app's page in the webadmin
