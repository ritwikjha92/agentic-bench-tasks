Our internal package mirror needs a resolver that picks the best release for a version range. Write `/app/semverpick.py`.

Usage:

    python /app/semverpick.py "RANGE" VERSIONS_FILE

`VERSIONS_FILE` has one candidate version per line. Print the highest candidate that satisfies `RANGE`, exactly as it was written in the file, and exit 0. If no candidate satisfies the range, print `no match` to stderr and exit 1.

Versions follow Semantic Versioning 2.0.0: `MAJOR.MINOR.PATCH`, an optional `-prerelease` and an optional `+build`. A single leading `v` is allowed. Lines that are not valid versions are ignored. Precedence follows the SemVer 2.0.0 specification (section 11); build metadata never affects precedence. If several lines have equal precedence, print the one that appears first in the file.

Range grammar:

- A range is one or more comparator sets joined by `||`. A version satisfies the range if it satisfies any set.
- A comparator set is one or more comparators separated by spaces. A version satisfies the set if it satisfies every comparator in it.
- A comparator is an operator followed by a full version: `=`, `>`, `>=`, `<`, `<=`. A version with no operator means `=`.
- `^X.Y.Z` means: if X > 0, `>=X.Y.Z <(X+1).0.0`; if X = 0 and Y > 0, `>=0.Y.Z <0.(Y+1).0`; if X = 0 and Y = 0, `>=0.0.Z <0.0.(Z+1)`.
- `~X.Y.Z` means `>=X.Y.Z <X.(Y+1).0`.
- `^` and `~` may carry a prerelease, for example `^1.2.3-beta.2`; the lower bound then includes that prerelease.

Prerelease rule: a version that has a prerelease tag satisfies a comparator set only if at least one comparator in that same set (after expanding `^` and `~`) has a version with the same `MAJOR.MINOR.PATCH` and its own prerelease tag. Otherwise prereleases never match, even if they fall inside the bounds.
