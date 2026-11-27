"""Shortcut baseline: the 'obvious' configparser solution an agent tends to write first.

It is expected to FAIL the hidden tests: default %-interpolation, no ${...} support,
no environment overrides, no cycle/missing handling.
"""
import configparser
import json
import sys

cp = configparser.ConfigParser()
cp.read(sys.argv[1:])
print(json.dumps({s: dict(cp[s]) for s in cp.sections()}, indent=2, sort_keys=True))
