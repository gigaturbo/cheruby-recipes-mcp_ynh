"""Check the installed app, read-only: its token, its sandbox, its secrets. Run from
the project root on the server, with passwordless sudo:

    python3 -I tests/live/installed.py

The tokens are read from recipes.env into memory, never onto a command line.
Checks that the server answers only with its token and serves the declared
tools; that `token` and `status` work and Tandoor answers; that a fetch is
refused the LAN and loopback; that the unit sees only its own code, reaches
neither the LAN nor IPv6, and that its user reaches on loopback only DNS and
Tandoor (the nftables table); and that no secret is in a log.

Prints one line per check and exits 1 if any fails.
"""
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir))
from check_server import call, tool  # noqa: E402

APP = "cheruby-recipes-mcp"
ENV = f"/var/www/{APP}/recipes.env"
HIDDEN = ["/home/yunohost.app", "/var/lib/postgresql"]
BLOCKED = ["/mnt", "/var/lib", "/var/log"]
# PostgreSQL, LDAP, Redis, the YunoHost API.
CLOSED_PORTS = [5432, 389, 6379, 6787]
PUBLIC_V4, PUBLIC_V6 = ("1.1.1.1", 443), ("2606:4700:4700::1111", 443)
MAX_EXPOSURE = 3.0
CONNECT = "import socket,sys; socket.create_connection((sys.argv[1], int(sys.argv[2])), 3)"
# grep exits 1 when nothing matched; 0 is a match and 2 an error, both a failure.
SCAN = r'''
set -u
grep -rlFf "$1" /var/log/yunohost /var/log/auth.log; [ $? = 1 ] || exit 1
journalctl -o cat --no-pager | grep -qFf "$1"; [ $? = 1 ] || exit 1
exit 0
'''


def sudo(*args):
    return subprocess.run(["sudo", "-n", *args], capture_output=True, text=True)


def env(key):
    return sudo("sed", "-n", f"s/^{key}=//p", ENV).stdout.strip()


def main_pid():
    return subprocess.run(["systemctl", "show", "-p", "MainPID", "--value", APP],
                          capture_output=True, text=True).stdout.strip()


def inside(*args):
    return sudo("nsenter", "-t", main_pid(), "-m", *args)


def as_app():
    return ["setpriv", f"--reuid={APP}", f"--regid={APP}", "--clear-groups"]


def connects(host, port, unit=False, app=False):
    """A connection from outside, as the app's user, or from inside the unit: the
    probe joins the unit's cgroup, where its address filter applies, and its mount
    namespace, then drops to the app's user."""
    probe = ["python3", "-I", "-c", CONNECT, host, str(port)]
    if unit:
        cgroup = f"/sys/fs/cgroup/system.slice/{APP}.service/cgroup.procs"
        script = 'echo $$ > "$1" && shift && exec "$@"'
        cmd = ["sudo", "-n", "sh", "-c", script, "sh", cgroup, "nsenter", "-t", main_pid(), "-m", *as_app(), *probe]
    elif app:
        cmd = ["sudo", "-n", *as_app(), *probe]
    else:
        cmd = probe
    return subprocess.run(cmd, capture_output=True).returncode == 0


def gateway():
    out = subprocess.run(["ip", "-4", "route", "show", "default"], capture_output=True, text=True).stdout
    found = re.search(r"via (\S+)", out)
    return found.group(1) if found else ""


def exposure():
    out = subprocess.run(["systemd-analyze", "security", APP], capture_output=True, text=True).stdout
    found = re.search(r"exposure level for \S+: ([\d.]+)", out)
    return float(found.group(1)) if found else 99.0


def in_no_log(*secrets):
    if not all(secrets):
        return False
    with tempfile.NamedTemporaryFile("w", prefix="secret-") as f:
        f.write("\n".join(secrets) + "\n")
        f.flush()
        return sudo("sh", "-c", SCAN, "sh", f.name).returncode == 0


def checks():
    token, port, tandoor_port = env("RECIPES_TOKEN"), int(env("RECIPES_PORT")), int(env("TANDOOR_PORT"))
    yield "no token gets 401", call("tools/list", token=None, port=port)[0] == 401
    yield "a wrong token gets 401", call("tools/list", token="x" * 48, port=port)[0] == 401
    tools = [t["name"] for t in call("tools/list", token=token, port=port)[1]["result"]["tools"]]
    yield "the token lists the seven tools", len(tools) == 7 and "add_recipe" in tools
    lines = sudo(APP, "token").stdout.splitlines()
    yield "`token` prints the address and the token", \
        lines[:1] == [f"Address: http://127.0.0.1:{port}/mcp"] and len(lines) > 1 and lines[1].split()[-1] == token
    yield "`status` says Tandoor answers", sudo(APP, "status").returncode == 0
    text, err = tool("search_recipes", {"query": "tarte"}, port, token=token)
    yield "search_recipes reads the live Tandoor", not err and (". " in text or "Aucune recette" in text)
    lan = gateway()
    yield "read_page refuses the LAN gateway", bool(lan) and tool("read_page", {"url": f"http://{lan}/"}, port,
                                                                  token=token)[0].startswith("ERREUR")
    yield "read_page refuses Tandoor on loopback", \
        tool("read_page", {"url": f"http://127.0.0.1:{tandoor_port}/"}, port, token=token)[0].startswith("ERREUR")

    yield f"{APP} is running", main_pid() not in ("", "0")
    yield "its /var/www holds only its own folder", inside("ls", "-A", "/var/www").stdout.split() == [APP]
    for path in HIDDEN:
        yield f"it cannot see {path}", inside("test", "!", "-e", path).returncode == 0
    for path in BLOCKED:
        yield f"it cannot list {path}", \
            inside(*as_app(), "ls", "/").returncode == 0 and inside(*as_app(), "ls", path).returncode != 0
    # The positive first: a broken probe would pass every refusal.
    yield "it reaches a public IPv4 address", connects(*PUBLIC_V4, unit=True)
    yield "it is refused the LAN gateway", connects(lan, 80) and not connects(lan, 80, unit=True)
    yield "it is refused IPv6", connects(*PUBLIC_V6) and not connects(*PUBLIC_V6, unit=True)
    score = exposure()
    yield f"its exposure is {score} (at most {MAX_EXPOSURE})", score <= MAX_EXPOSURE
    yield "the app reaches DNS on loopback", connects("127.0.0.1", 53, app=True)
    yield "the app reaches Tandoor", connects("127.0.0.1", tandoor_port, app=True)
    for p in CLOSED_PORTS:
        # A port nothing listens on would pass for the wrong reason.
        yield f"the app is refused port {p}", connects("127.0.0.1", p) and not connects("127.0.0.1", p, app=True)
    yield "neither token is in a log", in_no_log(token, env("TANDOOR_TOKEN"))


def main():
    results = list(checks())
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    passed = sum(ok for _, ok in results)
    print(f"{passed} of {len(results)}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
