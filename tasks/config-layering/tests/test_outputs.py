"""Hidden verifier for config-layering. Every test runs /app/cfgmerge.py as a subprocess."""
import json
import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

APP_DIR = Path(os.environ.get("APP_DIR", "/app"))
TOOL = APP_DIR / "cfgmerge.py"


def write(tmp_path, name, body):
    path = tmp_path / name
    path.write_text(textwrap.dedent(body).lstrip(), encoding="utf-8")
    return str(path)


def run(*files, env_extra=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("CFG__")}
    env.update(env_extra or {})
    return subprocess.run(
        [sys.executable, str(TOOL), *files],
        capture_output=True, text=True, env=env, timeout=20,
    )


def ok(*files, env_extra=None):
    proc = run(*files, env_extra=env_extra)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_tool_exists():
    assert TOOL.is_file()


def test_later_layer_overrides_earlier(tmp_path):
    a = write(tmp_path, "a.ini", "[s]\nx = 1\ny = 2\n")
    b = write(tmp_path, "b.ini", "[s]\ny = 3\n")
    assert ok(a, b) == {"s": {"x": "1", "y": "3"}}


def test_keys_case_insensitive_across_layers(tmp_path):
    a = write(tmp_path, "a.ini", "[db]\nHost = one\n")
    b = write(tmp_path, "b.ini", "[db]\nHOST = two\n")
    assert ok(a, b) == {"db": {"host": "two"}}


def test_section_names_case_sensitive(tmp_path):
    a = write(tmp_path, "a.ini", "[DB]\nk = upper\n[db]\nk = lower\n")
    assert ok(a) == {"DB": {"k": "upper"}, "db": {"k": "lower"}}


def test_repeated_section_in_one_file_merges(tmp_path):
    a = write(tmp_path, "a.ini", "[s]\nx = 1\n[t]\nz = 9\n[s]\nx = 2\ny = 3\n")
    assert ok(a) == {"s": {"x": "2", "y": "3"}, "t": {"z": "9"}}


def test_value_keeps_extra_equals_colon_and_semicolon(tmp_path):
    a = write(tmp_path, "a.ini", "[s]\nurl = a=b:c ; not a comment\nempty =\n")
    assert ok(a) == {"s": {"url": "a=b:c ; not a comment", "empty": ""}}


def test_percent_is_literal(tmp_path):
    a = write(tmp_path, "a.ini", "[s]\nfmt = 100% of %(name)s\n")
    assert ok(a)["s"]["fmt"] == "100% of %(name)s"


def test_same_and_cross_section_references_chain(tmp_path):
    a = write(tmp_path, "a.ini", """
        [net]
        host = example.org
        port = 8443
        origin = https://${host}:${port}
        [api]
        base = ${net:origin}/v2
        users = ${base}/users
    """)
    out = ok(a)
    assert out["api"]["users"] == "https://example.org:8443/v2/users"


def test_reference_key_is_case_insensitive(tmp_path):
    a = write(tmp_path, "a.ini", "[s]\nName = svc\nlabel = ${NAME}-${s:nAmE}\n")
    assert ok(a)["s"]["label"] == "svc-svc"


def test_double_dollar_is_literal(tmp_path):
    a = write(tmp_path, "a.ini", "[s]\nprice = $$5\nx = 1\ntext = $${x} costs ${price}\n")
    out = ok(a)
    assert out["s"]["price"] == "$5"
    assert out["s"]["text"] == "${x} costs $5"


def test_interpolation_uses_final_layered_values(tmp_path):
    a = write(tmp_path, "a.ini", "[s]\nhost = a\nurl = http://${host}\n")
    b = write(tmp_path, "b.ini", "[s]\nhost = b\n")
    assert ok(a, b)["s"]["url"] == "http://b"


def test_env_override_beats_every_file(tmp_path):
    a = write(tmp_path, "a.ini", "[db]\nhost = a\nurl = pg://${host}\n")
    b = write(tmp_path, "b.ini", "[db]\nhost = b\n")
    out = ok(a, b, env_extra={"CFG__db__HOST": "env-host"})
    assert out["db"] == {"host": "env-host", "url": "pg://env-host"}


def test_env_can_create_section_and_section_part_is_exact(tmp_path):
    a = write(tmp_path, "a.ini", "[db]\nhost = a\n")
    out = ok(a, env_extra={"CFG__DB__port": "5432", "CFG__extra__flag": "on"})
    assert out == {"db": {"host": "a"}, "DB": {"port": "5432"}, "extra": {"flag": "on"}}


def test_missing_reference_exits_3(tmp_path):
    a = write(tmp_path, "a.ini", "[s]\nx = ${nope:y}\n")
    proc = run(a)
    assert proc.returncode == 3
    assert "missing reference" in proc.stderr


def test_cycle_exits_2(tmp_path):
    a = write(tmp_path, "a.ini", "[s]\na = ${b}\nb = ${t:c}\n[t]\nc = ${s:a}\n")
    proc = run(a)
    assert proc.returncode == 2
    assert "cycle" in proc.stderr


def test_output_is_sorted_and_indented(tmp_path):
    a = write(tmp_path, "a.ini", "[zeta]\nb = 2\na = 1\n[alpha]\nk = v\n")
    proc = run(a)
    assert proc.returncode == 0
    expected = json.dumps({"alpha": {"k": "v"}, "zeta": {"a": "1", "b": "2"}}, indent=2, sort_keys=True)
    assert proc.stdout.strip() == expected


def test_shipped_examples(tmp_path):
    ex = APP_DIR / "examples"
    if not ex.is_dir():
        pytest.skip("examples only present inside the task image")
    out = ok(str(ex / "defaults.ini"), str(ex / "site.ini"))
    assert out["server"]["base_url"] == "http://0.0.0.0:9090"
    assert out["db"]["url"] == "postgres://db.internal/app"
