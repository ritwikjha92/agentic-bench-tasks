Write a command-line tool at `/app/cfgmerge.py` that merges layered INI configuration files and prints the result as JSON.

Usage:

    python /app/cfgmerge.py LAYER1.ini [LAYER2.ini ...]

Rules:

1. Layers are applied in the order given; a later file overrides keys from an earlier one. A section that appears more than once in the same file is merged, later keys winning.
2. Only `key = value` lines are used (the separator is `=`; everything after the first `=` is the value, trimmed of surrounding whitespace). Lines starting with `#` or `;` are comments. An empty value is allowed.
3. Section names are case-sensitive. Key names are case-insensitive and are printed in lower case.
4. Environment variables named `CFG__<section>__<key>` override every file. The section part is used exactly as written; the key part is case-insensitive like any other key. Such a variable can create a section or key that no file has.
5. After all layers and overrides are applied, values are interpolated:
   - `${key}` refers to a key in the same section;
   - `${section:key}` refers to a key in another section;
   - references can chain to any depth;
   - `$$` is a literal `$`;
   - `%` has no special meaning.
6. If a reference names a key or section that does not exist, print a message containing `missing reference` to stderr and exit with status 3.
7. If references form a cycle, print a message containing `cycle` to stderr and exit with status 2.
8. On success, print one JSON object to stdout mapping section name to an object of key to final string value, with sections and keys sorted, indented by 2 spaces, and exit with status 0.
