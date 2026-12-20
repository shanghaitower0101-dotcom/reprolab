# Project progress

## 2026-12-14 — Milestone 0 complete

- Verified the Ubuntu WSL project path and Linux environment. Python reported
  3.12.3 and Git reported 2.43.0.
- Documented the workflow in [AGENTS.md](../AGENTS.md) and introduced the
  project in the [README](../README.md).
- Defined research questions and limitations in the [vision](VISION.md).
  Added acceptance criteria to the [roadmap](ROADMAP.md) and Python
  exclusions to [`.gitignore`](../.gitignore).

## Milestone 1 complete — Process Execution Engine

- Added the frozen `ExecutionResult` and `run_command` in
  [runner.py](../reprolab/runner.py). The runner validates inputs, records
  raw streams and elapsed time, and distinguishes completed commands,
  timeouts and launch failures.
- All 14 [tests](../tests/test_runner.py) passed in Ubuntu WSL in 2.394 seconds.
  Tests include direct child cleanup, partial output and recovery after timeout.
  The [README](../README.md) documents the interface and test command.
- The runner is limited to trusted local programs. No repository audits or
  isolation controls have been implemented.

## Milestone 2 complete — Local CLI and baseline records

- Added child working directories and environment overrides, the
  [run CLI](../reprolab/__main__.py) and [version 1 records](../reprolab/records.py).
  The [README](../README.md) documents the format, exit codes and limits.
- Ubuntu WSL ran all 26 tests in 3.244 seconds with no failures or errors.
  The original 14 tests and 12 [new tests](../tests/test_baseline.py) cover
  parent state, argument boundaries, binary round trips, execution outcomes
  and record file errors.
- Only trusted local programs were exercised. Host metadata leaves the target
  runtime unknown. Commands, overrides and output can contain sensitive data.

## Next — Milestone 3

Plan clean environments and isolation controls using the
[roadmap](ROADMAP.md). Continue using trusted fixtures.
