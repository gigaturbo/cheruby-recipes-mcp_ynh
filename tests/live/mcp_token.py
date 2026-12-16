"""Check the installed app's tokens and command line, read-only. Run from the
project root on the server, with passwordless sudo:

    python3 -I tests/live/mcp_token.py

Checks that `cheruby-recipes-mcp token` prints the address and the token
recipes.env holds, that `status` says Tandoor answers, and that neither the
MCP token nor the Tandoor token is in a YunoHost log, auth.log or the
journal. The secrets go to a mode-600 file for grep, never onto a command
line: sudo logs its arguments.

Prints one line per check and exits 1 if any fails.
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _live import APP, env, sudo  # noqa: E402

# grep exits 1 when nothing matched; 0 is a match and 2 an error, both a failure.
SCAN = r'''
set -u
grep -rlFf "$1" /var/log/yunohost /var/log/auth.log; [ $? = 1 ] || exit 1
journalctl -o cat --no-pager | grep -qFf "$1"; [ $? = 1 ] || exit 1
exit 0
'''


def in_no_log(*secrets):
    if not all(secrets):
        return False
    with tempfile.NamedTemporaryFile("w", prefix="secret-") as f:
        f.write("\n".join(secrets) + "\n")
        f.flush()
        return sudo("sh", "-c", SCAN, "sh", f.name).returncode == 0


def checks():
    token, port = env("RECIPES_TOKEN"), env("RECIPES_PORT")
    lines = sudo(APP, "token").stdout.splitlines()
    yield "`token` prints the address", lines[:1] == [f"Address: http://127.0.0.1:{port}/mcp"]
    yield "`token` prints the token recipes.env holds", len(lines) > 1 and lines[1].split()[-1:] == [token]
    yield "`status` says Tandoor answers", sudo(APP, "status").returncode == 0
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
