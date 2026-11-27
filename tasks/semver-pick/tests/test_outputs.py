"""Hidden verifier for semver-pick. Every test runs /app/semverpick.py as a subprocess."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

APP_DIR = Path(os.environ.get("APP_DIR", "/app"))
TOOL = APP_DIR / "semverpick.py"


def pick(tmp_path, rng, versions):
    f = tmp_path / "versions.txt"
    f.write_text("\n".join(versions) + "\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(TOOL), rng, str(f)], capture_output=True, text=True, timeout=30)
    return proc


def best(tmp_path, rng, versions):
    proc = pick(tmp_path, rng, versions)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def test_tool_exists():
    assert TOOL.is_file()


def test_numeric_not_lexical_ordering(tmp_path):
    assert best(tmp_path, ">=1.0.0", ["1.9.0", "1.10.0", "1.2.0"]) == "1.10.0"


def test_caret_major(tmp_path):
    assert best(tmp_path, "^1.2.3", ["1.2.2", "1.2.3", "1.99.0", "2.0.0"]) == "1.99.0"


def test_caret_zero_minor(tmp_path):
    assert best(tmp_path, "^0.2.3", ["0.2.9", "0.3.0", "1.0.0"]) == "0.2.9"


def test_caret_zero_zero(tmp_path):
    assert best(tmp_path, "^0.0.3", ["0.0.3", "0.0.4", "0.1.0"]) == "0.0.3"


def test_tilde(tmp_path):
    assert best(tmp_path, "~1.4.2", ["1.4.1", "1.4.9", "1.5.0"]) == "1.4.9"


def test_and_set(tmp_path):
    assert best(tmp_path, ">=1.2.0 <1.5.0", ["1.1.0", "1.4.7", "1.5.0"]) == "1.4.7"


def test_or_sets(tmp_path):
    assert best(tmp_path, "<1.0.0 || >=3.0.0 <3.2.0", ["0.9.0", "2.5.0", "3.1.4", "3.2.0"]) == "3.1.4"


def test_bare_version_is_exact(tmp_path):
    assert best(tmp_path, "2.0.0", ["1.9.9", "2.0.0", "2.0.1"]) == "2.0.0"


def test_prerelease_excluded_without_matching_tuple(tmp_path):
    assert best(tmp_path, "^1.0.0", ["1.4.0", "1.5.0-beta.1"]) == "1.4.0"


def test_prerelease_below_upper_bound_still_excluded(tmp_path):
    assert best(tmp_path, ">=1.0.0 <2.0.0", ["1.9.0", "2.0.0-rc.1"]) == "1.9.0"


def test_prerelease_allowed_on_same_tuple(tmp_path):
    out = best(tmp_path, ">=1.5.0-alpha.1", ["1.5.0-alpha.0", "1.5.0-alpha.3", "1.5.1-alpha.9"])
    assert out == "1.5.0-alpha.3"


def test_prerelease_numeric_identifiers_compare_numerically(tmp_path):
    out = best(tmp_path, "^2.0.0-alpha.2", ["2.0.0-alpha.2", "2.0.0-alpha.10", "2.0.0-alpha.9"])
    assert out == "2.0.0-alpha.10"


def test_prerelease_precedence_rules(tmp_path):
    vs = ["1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta", "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1"]
    assert best(tmp_path, "<=1.0.0-rc.1", vs) == "1.0.0-rc.1"
    assert best(tmp_path, "<1.0.0-beta.11 >=1.0.0-alpha", vs) == "1.0.0-beta.2"
    assert best(tmp_path, "<1.0.0-alpha.beta >=1.0.0-alpha", vs) == "1.0.0-alpha.1"


def test_release_beats_its_prerelease(tmp_path):
    assert best(tmp_path, ">=1.0.0-rc.1", ["1.0.0-rc.1", "1.0.0"]) == "1.0.0"


def test_build_metadata_ignored_and_first_line_wins(tmp_path):
    out = best(tmp_path, "^3.0.0", ["3.1.0+build.9", "3.1.0+build.1", "3.0.5"])
    assert out == "3.1.0+build.9"


def test_original_text_printed(tmp_path):
    assert best(tmp_path, "^2.0.0", ["v2.3.0", "2.2.0"]) == "v2.3.0"


def test_invalid_lines_ignored(tmp_path):
    vs = ["01.2.3", "1.2", "1.2.3.4", "latest", "1.2.3-01", "1.2.4", ""]
    assert best(tmp_path, "^1.0.0", vs) == "1.2.4"


def test_no_match_exits_1(tmp_path):
    proc = pick(tmp_path, "^5.0.0", ["1.0.0", "4.9.9"])
    assert proc.returncode == 1
    assert "no match" in proc.stderr
    assert proc.stdout.strip() == ""


def test_shipped_example():
    ex = APP_DIR / "examples" / "versions.txt"
    if not ex.is_file():
        pytest.skip("example only present inside the task image")
    proc = subprocess.run([sys.executable, str(TOOL), "^1.2.0 || ^2.0.0", str(ex)], capture_output=True, text=True, timeout=30)
    assert proc.stdout.strip() == "v2.0.0+build.7"
