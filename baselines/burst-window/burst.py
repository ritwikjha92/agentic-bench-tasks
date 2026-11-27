"""Shortcut baseline: buckets by calendar minute on the raw timestamp text.

Expected to FAIL the hidden tests: no sliding window, no UTC conversion,
counts 429s, closed window semantics.
"""
import sys
from collections import Counter, defaultdict

buckets = defaultdict(Counter)
skipped = 0
for raw in open(sys.argv[1], encoding="utf-8"):
    parts = raw.split()
    if len(parts) != 5:
        skipped += 1
        continue
    ts, client = parts[0], parts[1]
    buckets[client][ts[:16]] += 1
rows = []
for client, c in buckets.items():
    minute, n = c.most_common(1)[0]
    rows.append((n, client, minute + ":00Z"))
rows.sort(key=lambda r: (-r[0], r[1]))
print("client,max_requests,window_start")
for n, client, start in rows:
    print(f"{client},{n},{start}")
print(f"skipped {skipped}", file=sys.stderr)
