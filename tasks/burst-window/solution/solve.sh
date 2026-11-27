#!/usr/bin/env bash
# Reference solution: writes the oracle implementation into the app directory.
set -euo pipefail
APP_DIR="${APP_DIR:-/app}"
cat > "${APP_DIR}/burst.py" <<'PY'
import argparse
import sys
from collections import defaultdict
from datetime import datetime, timezone


def parse(line):
    parts = line.split()
    if len(parts) != 5:
        return None
    ts, client, _method, _path, status = parts
    try:
        when = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        code = int(status)
    except ValueError:
        return None
    if when.tzinfo is None:
        return None
    return when.astimezone(timezone.utc), client, code


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--window", type=int, default=60)
    args = ap.parse_args(argv[1:])

    times = defaultdict(list)
    skipped = 0
    with open(args.log, encoding="utf-8") as fh:
        for raw in fh:
            if not raw.strip():
                skipped += 1
                continue
            rec = parse(raw)
            if rec is None:
                skipped += 1
                continue
            when, client, code = rec
            if code == 429:
                continue
            times[client].append(when.timestamp())

    rows = []
    for client, ts in times.items():
        ts.sort()
        best, best_start, j = 0, ts[0], 0
        for i, start in enumerate(ts):
            while j < len(ts) and ts[j] < start + args.window:
                j += 1
            if j - i > best:
                best, best_start = j - i, start
        stamp = datetime.fromtimestamp(best_start, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rows.append((best, client, stamp))

    rows.sort(key=lambda r: (-r[0], r[1]))
    print("client,max_requests,window_start")
    for best, client, stamp in rows:
        print(f"{client},{best},{stamp}")
    print(f"skipped {skipped}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
PY
