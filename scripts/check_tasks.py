"""Run every task's hidden tests against its oracle and against its shortcut baseline.

A task is healthy when the oracle passes every test and the shortcut fails at least one.
Runs without Docker: each run gets a fresh temporary APP_DIR that stands in for /app.

    python scripts/check_tasks.py            # all tasks
    python scripts/check_tasks.py semver-pick
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS = ROOT / "tasks"
BASELINES = ROOT / "baselines"


def prepare(task: Path, app: Path) -> None:
    examples = task / "environment" / "examples"
    if examples.is_dir():
        shutil.copytree(examples, app / "examples")


def run_pytest(task: Path, app: Path) -> tuple[int, int]:
    env = dict(os.environ, APP_DIR=str(app))
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(task / "tests" / "test_outputs.py")],
        capture_output=True, text=True, env=env, cwd=app,
    )
    output = proc.stdout + "\n" + proc.stderr
    # A collection error or interpreter crash may not produce a normal
    # pytest summary. Treat it as a failure instead of silently reading 0/0.
    summaries = re.findall(r"(?:(\d+) passed)?(?:,?\s*(\d+) failed)?(?:,?\s*(\d+) error)?", output)
    passed = failed = errors = 0
    for p, f, e in summaries:
        if p or f or e:
            passed, failed, errors = int(p or 0), int(f or 0), int(e or 0)
    if proc.returncode != 0 and failed == 0 and errors == 0:
        errors = 1
    return passed, failed + errors


def check(task: Path) -> dict:
    with tempfile.TemporaryDirectory() as d:
        app = Path(d)
        prepare(task, app)
        subprocess.run(["bash", str(task / "solution" / "solve.sh")], check=True, env=dict(os.environ, APP_DIR=str(app)))
        oracle = run_pytest(task, app)
    with tempfile.TemporaryDirectory() as d:
        app = Path(d)
        prepare(task, app)
        for f in (BASELINES / task.name).iterdir():
            shutil.copy(f, app / f.name)
        shortcut = run_pytest(task, app)
    healthy = oracle[1] == 0 and oracle[0] > 0 and shortcut[1] > 0
    return {"task": task.name, "oracle_passed": oracle[0], "oracle_failed": oracle[1],
            "shortcut_passed": shortcut[0], "shortcut_failed": shortcut[1], "healthy": healthy}


def main(argv: list[str]) -> int:
    names = argv[1:] or sorted(p.name for p in TASKS.iterdir() if p.is_dir())
    results = [check(TASKS / n) for n in names]
    for r in results:
        mark = "OK " if r["healthy"] else "BAD"
        print(f"{mark} {r['task']:<18} oracle {r['oracle_passed']} passed / {r['oracle_failed']} failed   "
              f"shortcut {r['shortcut_passed']} passed / {r['shortcut_failed']} failed")
    Path(ROOT / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    return 0 if all(r["healthy"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
