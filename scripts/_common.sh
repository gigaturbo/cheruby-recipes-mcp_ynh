#!/bin/bash

# Shared steps between install, upgrade, restore, config and remove.

# Tandoor on this server: its port and domain, read again at each configure,
# so a Tandoor moved to another port or domain is followed.
recipes_tandoor() {
    yunohost app list --output-as json | grep -q '"id": "tandoor"' \
        || ynh_die "Tandoor is not installed on this server: this app adds recipes to it."
    tandoor_port=$(ynh_app_setting_get --app=tandoor --key=port)
    tandoor_domain=$(ynh_app_setting_get --app=tandoor --key=domain)
    tandoor_dir=$(ynh_app_setting_get --app=tandoor --key=install_dir)
}

# The tool server: Python files, root-owned, read by the app's user through
# its group, so a stolen process cannot rewrite what it runs. The command
# runs them with python3 -I.
recipes_install_code() {
    mkdir -p "$install_dir/app"
    install -o root -g "$app" -m 640 "$YNH_APP_BASEDIR"/app/*.py "$YNH_APP_BASEDIR/app/mcp-tools.json" "$install_dir/app/"
    ynh_config_add --template="cheruby-recipes-mcp" --destination="/usr/local/bin/$app"
    chown root:root "/usr/local/bin/$app"
    chmod 755 "/usr/local/bin/$app"
}

# Runs Python in Tandoor's own Django shell, as Tandoor's user, with its env.
# The secrets travel in the environment, never on a command line.
recipes_tandoor_shell() {
    runuser -u tandoor -- bash -c "cd '$tandoor_dir' && set -a && . ./.env && set +a && exec venv/bin/python manage.py shell" \
        > /dev/null
}

# Makes a read-write Tandoor API token for the install's Tandoor user, as
# Tandoor's own token page does, and deletes the one this app held before.
# Valid ten years: rotation is the panel's New Tandoor token button.
recipes_new_tandoor_token() {
    local old new
    set +o xtrace
    old=$(ynh_app_setting_get --key=tandoor_token)
    new="tda_$(cat /proc/sys/kernel/random/uuid | tr - _)"
    RECIPES_USER="$tandoor_user" RECIPES_OLD="$old" RECIPES_NEW="$new" recipes_tandoor_shell <<'EOF' \
        || { set -o xtrace; ynh_die "Tandoor refused the new token: is $tandoor_user a Tandoor user?"; }
import os
from datetime import timedelta
from django.contrib.auth.models import User
from django.utils import timezone
from oauth2_provider.models import AccessToken
user = User.objects.get(username=os.environ["RECIPES_USER"])
if os.environ["RECIPES_OLD"]:
    AccessToken.objects.filter(token=os.environ["RECIPES_OLD"]).delete()
AccessToken.objects.create(user=user, token=os.environ["RECIPES_NEW"], scope="read write",
                           expires=timezone.now() + timedelta(days=3650))
EOF
    ynh_app_setting_set --key=tandoor_token --value="$new"
    set -o xtrace
}

# Deletes the Tandoor token this app holds, if Tandoor is still there.
recipes_drop_tandoor_token() {
    local old
    set +o xtrace
    old=$(ynh_app_setting_get --key=tandoor_token)
    if [ -n "$old" ] && [ -n "${tandoor_dir:-}" ] && [ -d "$tandoor_dir" ]; then
        RECIPES_OLD="$old" recipes_tandoor_shell <<'EOF' || ynh_print_warn "The Tandoor token could not be deleted: remove it on Tandoor's token page."
import os
from oauth2_provider.models import AccessToken
AccessToken.objects.filter(token=os.environ["RECIPES_OLD"]).delete()
EOF
    fi
    set -o xtrace
}

# Renders recipes.env (root 600) from the settings, the firewall table and
# the unit. The gateway's token is made once and kept in the app settings.
# The trace stays off while secrets are read and written: a traced value
# reaches yunohost-cli.log, which YunoHost does not redact.
recipes_configure() {
    set +o xtrace
    local token
    token=$(ynh_app_setting_get --key=mcp_token)
    token=${token:-$(ynh_string_random --length=48)}
    ynh_app_setting_set --key=mcp_token --value="$token"
    {
        echo "RECIPES_PORT=$port"
        echo "RECIPES_TOKEN=$token"
        echo "TANDOOR_PORT=$tandoor_port"
        echo "TANDOOR_HOST=$tandoor_domain"
        echo "TANDOOR_TOKEN=$(ynh_app_setting_get --key=tandoor_token)"
    } > "$install_dir/recipes.env"
    set -o xtrace

    chown -R root:"$app" "$install_dir"
    chmod -R u=rwX,g=rX,o= "$install_dir"
    chown root:root "$install_dir/recipes.env"
    chmod 600 "$install_dir/recipes.env"

    recipes_firewall

    ynh_config_add_systemd
    yunohost service add "$app" --description="Cheruby Recipes, Tandoor and web recipes as MCP tools"
}

# The app's user reaches on loopback only DNS and Tandoor: a table in
# /etc/nftables.d, which every boot and firewall reload loads after its flush.
# A file nftables cannot load would leave the host with no firewall at boot,
# so the whole set is checked before this table is loaded alone, leaving the
# other tables as they are. A set already broken without it is warned, never
# fatal, so an upgrade or a restore does not fail on it.
recipes_firewall() {
    local uid ports baseline=1 file="/etc/nftables.d/$app.conf"
    uid=$(id -u "$app")
    ports="$tandoor_port"
    [ -e "$file" ] && mv "$file" "$file.previous"
    nft -c -f /etc/nftables.conf > /dev/null 2>&1 || baseline=0
    ynh_config_add --template="nftables.conf" --destination="$file"
    if [ "$baseline" = 1 ] && ! nft -c -f /etc/nftables.conf; then
        ynh_safe_rm "$file"
        [ -e "$file.previous" ] && mv "$file.previous" "$file"
        ynh_die "nftables refuses the new $file; the previous one is kept and nothing was loaded."
    fi
    ynh_safe_rm "$file.previous"
    if [ "$baseline" = 0 ]; then
        ynh_print_warn "The host's nftables set fails to load without this app's table: check /etc/nftables.conf and /etc/nftables.d. This table is loaded alone meanwhile."
        nft -c -f "$file" || ynh_die "nftables refuses $file."
    fi
    nft -f "$file"
}

recipes_start() {
    ynh_systemctl --service="$app" --action="restart" --log_path="systemd" \
        --wait_until="cheruby-recipes-mcp: MCP at" --timeout=30
}
