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

## Next — Milestone 2

Plan a local CLI, working directory selection, environment overrides and
baseline records using the [roadmap](ROADMAP.md) acceptance criteria.
