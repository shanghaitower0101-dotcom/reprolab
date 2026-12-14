# Project progress

## 2026-12-14 — Milestone 0 complete

- Verified the Ubuntu WSL project path and Linux environment. Python reported
  3.12.3 and Git reported 2.43.0.
- Documented the workflow in [AGENTS.md](../AGENTS.md) and introduced the
  project in the [README](../README.md).
- Defined research questions and limitations in the [vision](VISION.md).
  Added acceptance criteria to the [roadmap](ROADMAP.md) and Python
  exclusions to [`.gitignore`](../.gitignore).

## Current status

Repository setup is complete. No application code, test suite or audit
results exist yet. No dependencies were installed for Milestone 0.

## Next — Milestone 1

Define how the Process Execution Engine will represent a completed command,
a timeout and a failure to launch. Use small trusted Python programs to
verify output capture, exit codes, duration and timeout handling. The CLI
and repository installation come later.
