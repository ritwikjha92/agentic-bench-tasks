# agentic-bench-tasks

Three original **Terminal-Bench-style tasks** for evaluating AI coding agents, written the way
benchmark tasks are reviewed in practice: a clear instruction, a Docker environment, a reference
(oracle) solution, a hidden pytest verifier, and a deliberately naive **shortcut baseline** that
must fail.

Each task is built around a few plausible-but-wrong assumptions that an agent is likely to make on
a first attempt. The verifier is written to catch exactly those, without testing anything the
instruction does not state.

| Task | Difficulty | What it asks for | Assumptions it punishes |
| --- | --- | --- | --- |
| [`config-layering`](tasks/config-layering) | medium | Merge layered INI files plus `CFG__` env overrides, then resolve `${section:key}` references | configparser `%`-interpolation, case rules for keys vs sections, env applied too early, no cycle detection |
| [`burst-window`](tasks/burst-window) | medium | Per-client peak request count in any sliding `[t, t+60s)` window from unordered, multi-time-zone access logs | calendar-minute buckets, sorted input, local-time comparison, closed windows, counting `429`s |
| [`semver-pick`](tasks/semver-pick) | hard | Pick the highest version matching an npm-style range (`^`, `~`, `||`, comparator sets) | string sorting, lexical prerelease order (`alpha.10` < `alpha.2`), prereleases leaking into ranges, `^0.x` semantics, build metadata |

## Results

`scripts/check_tasks.py` runs every hidden test against the oracle and against the shortcut
baseline (no Docker needed; a temporary directory stands in for `/app`):

```
OK  burst-window       oracle 17 passed / 0 failed   shortcut 7 passed / 10 failed
OK  config-layering    oracle 17 passed / 0 failed   shortcut 6 passed / 11 failed
OK  semver-pick        oracle 20 passed / 0 failed   shortcut 9 passed / 11 failed
```

A task counts as healthy only when the oracle passes **every** test and the shortcut fails **at
least one**. The numbers are also written to [`results.json`](results.json). No frontier-model
results are claimed here; the shortcut baselines are hand-written to mimic common first attempts.

## Layout (Harbor / Terminal-Bench 2 style)

```
tasks/<name>/
  instruction.md          what the agent sees
  task.toml               metadata, timeouts, expected failure modes
  environment/Dockerfile  the container the agent works in (examples copied to /app/examples)
  solution/solve.sh       oracle: writes the reference implementation into /app
  tests/test.sh           verifier entry point (writes /logs/verifier/reward.txt)
  tests/test_outputs.py   hidden pytest verifier
baselines/<name>/         naive shortcut solution that must fail
scripts/check_tasks.py    oracle-vs-shortcut harness
```

## Run it

```bash
pip install -r requirements-dev.txt
python scripts/check_tasks.py               # all tasks
python scripts/check_tasks.py semver-pick   # one task

# inside the real image
docker build -t semver tasks/semver-pick/environment
docker run --rm -v "$PWD/tasks/semver-pick/solution:/solution:ro" \
  -v "$PWD/tasks/semver-pick/tests:/tests:ro" semver \
  bash -c "bash /solution/solve.sh && bash /tests/test.sh"
```

CI runs the oracle-vs-shortcut harness, the static quality gate
[taskcheck](https://github.com/ritwikjha92/taskcheck) in `--strict` mode, and every oracle inside
its Docker image.

## Design notes

- **Spec before tests.** Every behaviour a test checks (exit codes, sort order, window boundaries,
  prerelease rule) is stated in `instruction.md`; nothing is tested that the prompt leaves open.
- **No answer leakage.** The instruction names the interface (file names, CSV header, flags) but
  never the expected values; `taskcheck` verifies this.
- **Deterministic verifiers.** Randomised tests use fixed seeds and are cross-checked against a
  brute-force reference inside the test file.
- **Performance where it matters.** `burst-window` includes a 120k-line log, so a solution has to
  use a sorted two-pointer pass rather than rescanning every window.

MIT licensed.
