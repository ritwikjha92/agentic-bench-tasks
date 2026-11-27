#!/usr/bin/env bash
# Reference solution: writes the oracle implementation into the app directory.
set -euo pipefail
APP_DIR="${APP_DIR:-/app}"
cat > "${APP_DIR}/semverpick.py" <<'PY'
import re
import sys
from functools import cmp_to_key

NUM = r"0|[1-9]\d*"
IDENT = r"(?:0|[1-9]\d*|\d*[A-Za-z-][0-9A-Za-z-]*)"
VERSION = re.compile(
    rf"^v?({NUM})\.({NUM})\.({NUM})"
    rf"(?:-({IDENT}(?:\.{IDENT})*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?$"
)
COMPARATOR = re.compile(r"^(>=|<=|>|<|=|\^|~)?(.+)$")


def parse(text):
    m = VERSION.match(text.strip())
    if not m:
        return None
    pre = tuple(m.group(4).split(".")) if m.group(4) else ()
    return int(m.group(1)), int(m.group(2)), int(m.group(3)), pre


def cmp_ident(a, b):
    an, bn = a.isdigit(), b.isdigit()
    if an and bn:
        return (int(a) > int(b)) - (int(a) < int(b))
    if an != bn:
        return -1 if an else 1
    return (a > b) - (a < b)


def cmp(v, w):
    if v[:3] != w[:3]:
        return -1 if v[:3] < w[:3] else 1
    pv, pw = v[3], w[3]
    if pv == pw:
        return 0
    if not pv:
        return 1
    if not pw:
        return -1
    for a, b in zip(pv, pw):
        c = cmp_ident(a, b)
        if c:
            return c
    return (len(pv) > len(pw)) - (len(pv) < len(pw))


def expand(token):
    m = COMPARATOR.match(token)
    if not m:
        raise ValueError(token)
    op, ver = m.group(1) or "=", parse(m.group(2))
    if ver is None:
        raise ValueError(token)
    x, y, z, pre = ver
    if op == "^":
        if x > 0:
            upper = (x + 1, 0, 0, ())
        elif y > 0:
            upper = (0, y + 1, 0, ())
        else:
            upper = (0, 0, z + 1, ())
        return [(">=", ver), ("<", upper)]
    if op == "~":
        return [(">=", ver), ("<", (x, y + 1, 0, ()))]
    return [(op, ver)]


TESTS = {
    "=": lambda c: c == 0, ">": lambda c: c > 0, ">=": lambda c: c >= 0,
    "<": lambda c: c < 0, "<=": lambda c: c <= 0,
}


def satisfies_set(v, comparators):
    if not all(TESTS[op](cmp(v, ver)) for op, ver in comparators):
        return False
    if v[3]:
        return any(ver[3] and ver[:3] == v[:3] for _, ver in comparators)
    return True


def main(argv):
    if len(argv) != 3:
        print("usage: semverpick.py RANGE VERSIONS_FILE", file=sys.stderr)
        return 2
    sets = []
    for part in argv[1].split("||"):
        comps = []
        for token in part.split():
            comps.extend(expand(token))
        if comps:
            sets.append(comps)
    best = None
    with open(argv[2], encoding="utf-8") as fh:
        for raw in fh:
            text = raw.strip()
            v = parse(text)
            if v is None or not any(satisfies_set(v, s) for s in sets):
                continue
            if best is None or cmp(v, best[0]) > 0:
                best = (v, text)
    if best is None:
        print("no match", file=sys.stderr)
        return 1
    print(best[1])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
PY
