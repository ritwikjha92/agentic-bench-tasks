#!/usr/bin/env bash
# Reference solution: writes the oracle implementation into the app directory.
set -euo pipefail
APP_DIR="${APP_DIR:-/app}"
cat > "${APP_DIR}/cfgmerge.py" <<'PY'
import json
import os
import re
import sys

REF = re.compile(r"\$\$|\$\{([^}]*)\}")


class Missing(Exception):
    pass


class Cycle(Exception):
    pass


def parse_into(path, data):
    section = None
    with open(path, encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line[0] in "#;":
                continue
            if line.startswith("[") and line.endswith("]"):
                section = line[1:-1].strip()
                data.setdefault(section, {})
                continue
            if section is None or "=" not in line:
                continue
            key, value = line.split("=", 1)
            data[section][key.strip().lower()] = value.strip()


def apply_env(data):
    for name, value in os.environ.items():
        if not name.startswith("CFG__"):
            continue
        parts = name[len("CFG__"):].split("__", 1)
        if len(parts) != 2 or not parts[0] or not parts[1]:
            continue
        data.setdefault(parts[0], {})[parts[1].lower()] = value


def resolve_all(data):
    done = {}

    def resolve(section, key, stack):
        node = (section, key)
        if node in done:
            return done[node]
        if node in stack:
            raise Cycle(f"cycle at {section}:{key}")
        if section not in data or key not in data[section]:
            raise Missing(f"missing reference {section}:{key}")
        stack.add(node)

        def sub(match):
            if match.group(0) == "$$":
                return "$"
            ref = match.group(1)
            if ":" in ref:
                ref_section, ref_key = ref.split(":", 1)
            else:
                ref_section, ref_key = section, ref
            return resolve(ref_section, ref_key.lower(), stack)

        value = REF.sub(sub, data[section][key])
        stack.discard(node)
        done[node] = value
        return value

    return {
        s: {k: resolve(s, k, set()) for k in sorted(keys)}
        for s, keys in sorted(data.items())
    }


def main(argv):
    if len(argv) < 2:
        print("usage: cfgmerge.py LAYER.ini [...]", file=sys.stderr)
        return 64
    data = {}
    for path in argv[1:]:
        parse_into(path, data)
    apply_env(data)
    try:
        result = resolve_all(data)
    except Cycle as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except Missing as exc:
        print(str(exc), file=sys.stderr)
        return 3
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
PY
