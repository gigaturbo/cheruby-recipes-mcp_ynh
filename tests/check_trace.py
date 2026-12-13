"""Every line of scripts/ that reads or writes a token runs with the shell trace off.
Run from the project root:

    python3 -I tests/check_trace.py

YunoHost runs the scripts with `set -x` and keeps the trace in
yunohost-cli.log, unredacted: a token expanded while the trace is on lands
there. Reads the scripts line by line, following `set +o xtrace` and
`set -o xtrace`, and fails on a token line outside such a block.

Prints one line per script and exits 1 if any fails.
"""
import glob
import re
import sys

SECRET = re.compile(r"--key=(mcp_token|tandoor_token)|RECIPES_(OLD|NEW)=|\$token\b|\$new\b|\$old\b")


def leaks(path):
    off, found = False, []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            code = line.split("#", 1)[0] if not line.lstrip().startswith("#") else ""
            if "set +o xtrace" in code:
                off = True
            # A failure path that turns the trace back on and dies leaves the next lines untraced.
            elif "set -o xtrace" in code and not re.search(r"set -o xtrace;\s*ynh_die", code):
                off = False
            elif SECRET.search(code) and not off:
                found.append(n)
    return found


def main():
    failed = 0
    for path in sorted(glob.glob("scripts/*")):
        lines = leaks(path)
        print(f"{'FAIL' if lines else 'PASS'} {path}" + (f": a token with the trace on, line {lines}" if lines else ""))
        failed += bool(lines)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
