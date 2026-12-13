"""Static check of the systemd units in conf/, before they are rendered.
Run from the project root:

    python3 -I tests/check_units.py

Pins the rules of the unit that no probe from outside its cgroup sees:
every private IPv4 range and all of IPv6 denied, with no IPAddressAllow=
(the nftables table narrows IPv4 loopback instead), no AF_UNIX, the app's
own user, and /var/www an empty read-only tmpfs.

Prints one line per check and exits 1 if any fails.
"""

import sys

UNITS = ["conf/systemd.service"]
DENY = {"0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "169.254.0.0/16", "172.16.0.0/12",
        "192.168.0.0/16", "224.0.0.0/3", "::/0"}


def settings(path):
    """{key: [values]} of a unit, each assignment added, an empty one clearing."""
    found = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if "=" not in line or line.startswith(("#", ";")):
                continue
            key, value = (part.strip() for part in line.split("=", 1))
            found[key] = found.get(key, []) + value.split() if value else []
    return found


def checks():
    for path in UNITS:
        s = settings(path)
        yield f"{path}: denies every private range and IPv6", DENY <= set(s.get("IPAddressDeny", []))
        yield f"{path}: allows no address back", not s.get("IPAddressAllow")
        yield f"{path}: no AF_UNIX", s.get("RestrictAddressFamilies") == ["AF_INET", "AF_INET6"]
        yield f"{path}: runs as the app's user", s.get("User") == ["__APP__"]
        yield f"{path}: /var/www is an empty read-only tmpfs", s.get("TemporaryFileSystem") == ["/var/www:ro"]
    s = settings(UNITS[0])
    yield f"{UNITS[0]}: no writable executable memory", s.get("MemoryDenyWriteExecute") == ["true"]


def main():
    results = list(checks())
    for name, ok in results:
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    passed = sum(ok for _, ok in results)
    print(f"{passed} of {len(results)}")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
