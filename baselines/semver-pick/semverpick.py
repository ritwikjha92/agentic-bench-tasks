"""Shortcut baseline: tuple comparison with a lexical prerelease tie-break.

Expected to FAIL the hidden tests: prereleases match freely, prerelease ids
compare as strings, ^0.x is treated like ^1.x, no || support.
"""
import sys

def key(text):
    core = text.lstrip("v").split("+")[0]
    base, _, pre = core.partition("-")
    nums = tuple(int(x) for x in base.split("."))
    if len(nums) != 3:
        raise ValueError(text)
    return nums, (pre == "", pre)

spec = sys.argv[1].strip()
op = spec[0] if spec[0] in "^~" else ""
low = key(spec.lstrip("^~>=<"))
cands = []
for line in open(sys.argv[2], encoding="utf-8"):
    t = line.strip()
    try:
        k = key(t)
    except Exception:
        continue
    if k < low:
        continue
    if op == "^" and k[0][0] != low[0][0]:
        continue
    if op == "~" and k[0][:2] != low[0][:2]:
        continue
    cands.append((k, t))
if not cands:
    print("no match", file=sys.stderr)
    sys.exit(1)
print(max(cands)[1])
