"""Hidden verifier for burst-window. Every test runs /app/burst.py as a subprocess."""
import os
import random
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

APP_DIR = Path(os.environ.get("APP_DIR", "/app"))
TOOL = APP_DIR / "burst.py"
BASE = datetime(2026, 3, 8, 10, 0, 0, tzinfo=timezone.utc)


def stamp(seconds, offset_minutes=0):
    tz = timezone(timedelta(minutes=offset_minutes))
    t = (BASE + timedelta(seconds=seconds)).astimezone(tz)
    s = t.isoformat()
    return s.replace("+00:00", "Z") if offset_minutes == 0 else s


def line(seconds, client, status=200, offset=0):
    return f"{stamp(seconds, offset)} {client} GET /v1/x {status}"


def run(tmp_path, lines, *extra):
    log = tmp_path / "access.log"
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    proc = subprocess.run([sys.executable, str(TOOL), str(log), *extra],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    rows = proc.stdout.strip().splitlines()
    assert rows[0] == "client,max_requests,window_start"
    return [r.split(",") for r in rows[1:]], proc.stderr


def test_tool_exists():
    assert TOOL.is_file()


def test_sliding_window_not_calendar_minute(tmp_path):
    # 3 requests straddle the 10:01:00 minute boundary within 20 seconds.
    rows, _ = run(tmp_path, [line(50, "a"), line(55, "a"), line(65, "a"), line(200, "a")])
    assert rows == [["a", "3", "2026-03-08T10:00:50Z"]]


def test_window_end_is_exclusive(tmp_path):
    rows, _ = run(tmp_path, [line(0, "a"), line(60, "a")])
    assert rows == [["a", "1", "2026-03-08T10:00:00Z"]]
    rows, _ = run(tmp_path, [line(0, "a"), line(59, "a")])
    assert rows == [["a", "2", "2026-03-08T10:00:00Z"]]


def test_unsorted_input(tmp_path):
    lines = [line(s, "a") for s in (300, 10, 305, 20, 310, 30, 315)]
    rows, _ = run(tmp_path, lines)
    assert rows == [["a", "4", "2026-03-08T10:05:00Z"]]


def test_mixed_offsets_are_normalised_to_utc(tmp_path):
    lines = [line(0, "a", offset=330), line(10, "a", offset=-480), line(20, "a"), line(40, "a", offset=60)]
    rows, _ = run(tmp_path, lines)
    assert rows == [["a", "4", "2026-03-08T10:00:00Z"]]


def test_window_start_printed_in_utc(tmp_path):
    rows, _ = run(tmp_path, [line(7, "a", offset=-300)])
    assert rows == [["a", "1", "2026-03-08T10:00:07Z"]]


def test_429_not_counted_but_other_errors_are(tmp_path):
    lines = [line(0, "a", 429), line(1, "a", 429), line(2, "a", 500), line(3, "a", 404)]
    rows, _ = run(tmp_path, lines)
    assert rows == [["a", "2", "2026-03-08T10:00:02Z"]]


def test_client_with_only_429_is_omitted(tmp_path):
    rows, _ = run(tmp_path, [line(0, "a"), line(1, "b", 429)])
    assert rows == [["a", "1", "2026-03-08T10:00:00Z"]]


def test_duplicate_lines_each_count(tmp_path):
    rows, _ = run(tmp_path, [line(5, "a")] * 3)
    assert rows == [["a", "3", "2026-03-08T10:00:05Z"]]


def test_earliest_start_among_ties(tmp_path):
    lines = [line(s, "a") for s in (0, 10, 100, 110)]
    rows, _ = run(tmp_path, lines)
    assert rows == [["a", "2", "2026-03-08T10:00:00Z"]]


def test_sort_by_count_desc_then_client(tmp_path):
    lines = [line(0, "zed"), line(1, "zed"), line(0, "amy"), line(1, "amy"), line(0, "bob")]
    rows, _ = run(tmp_path, lines)
    assert [r[0] for r in rows] == ["amy", "zed", "bob"]


def test_malformed_lines_skipped_and_counted(tmp_path):
    lines = [line(0, "a"), "garbage", "2026-13-40T99:00:00Z a GET /x 200",
             f"{stamp(1)} a GET /x two-hundred", f"{stamp(2)} a GET /x 200 extra", line(3, "a")]
    rows, err = run(tmp_path, lines)
    assert rows == [["a", "2", "2026-03-08T10:00:00Z"]]
    assert "skipped 4" in err


def test_skipped_zero_reported(tmp_path):
    _, err = run(tmp_path, [line(0, "a")])
    assert "skipped 0" in err


def test_custom_window(tmp_path):
    lines = [line(s, "a") for s in (0, 5, 9, 10, 25)]
    rows, _ = run(tmp_path, lines, "--window", "10")
    assert rows == [["a", "3", "2026-03-08T10:00:00Z"]]


def brute(times, window):
    best, start = 0, None
    for t in sorted(times):
        n = sum(1 for u in times if t <= u < t + window)
        if n > best:
            best, start = n, t
    return best, start


def test_randomised_against_brute_force(tmp_path):
    rng = random.Random(1234)
    lines, truth = [], {}
    for client in ("c1", "c2", "c3", "c4"):
        secs = [rng.randint(0, 900) for _ in range(rng.randint(5, 60))]
        truth[client] = secs
        for s in secs:
            lines.append(line(s, client, offset=rng.choice([0, 330, -480, 60])))
    rng.shuffle(lines)
    rows, _ = run(tmp_path, lines)
    got = {r[0]: (int(r[1]), r[2]) for r in rows}
    for client, secs in truth.items():
        n, start = brute(secs, 60)
        assert got[client] == (n, (BASE + timedelta(seconds=start)).strftime("%Y-%m-%dT%H:%M:%SZ"))


def test_large_input_is_fast(tmp_path):
    rng = random.Random(7)
    lines = [line(rng.randint(0, 86_400), f"c{rng.randint(0, 50)}") for _ in range(120_000)]
    rows, _ = run(tmp_path, lines)
    assert len(rows) == 51


def test_shipped_example():
    ex = APP_DIR / "examples" / "access.log"
    if not ex.is_file():
        pytest.skip("example only present inside the task image")
    proc = subprocess.run([sys.executable, str(TOOL), str(ex)], capture_output=True, text=True, timeout=30)
    assert proc.stdout.strip().splitlines() == [
        "client,max_requests,window_start",
        "alpha,3,2026-03-08T10:00:05Z",
        "beta,1,2026-03-08T10:00:20Z",
    ]
    assert "skipped 1" in proc.stderr
