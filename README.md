# ReproLab

ReproLab is a planned local command-line tool for investigating whether a
Python project runs in a clean Linux environment and which environmental
conditions affect its behavior.

**Status — Milestone 0 complete.** This repository contains project plans and
contributor guidance. There is no executable auditor or installation step yet.

## Why build it?

A script might find its configuration when launched from its project directory
and fail when launched from elsewhere. A successful run on the author's machine
leaves that dependency invisible. ReproLab aims to make such differences easy
to reproduce and inspect.

## Planned approach

- The **Reproducibility Engine** will attempt installation and execution in
  a defined clean environment and record where either step fails.
- **AssumptionBreaker** will repeat a baseline run while changing one condition
  at a time, such as the working directory or an environment variable.

Both engines will use the same execution records. Rule-based diagnostics will
link findings to those records and distinguish observations from possible
explanations. The long-term goal is an empirical study of reproducibility
across open-source Python projects.

## Where to start

The [roadmap](docs/ROADMAP.md) defines the first implementation milestone,
a process runner for trusted local programs. See the [vision](docs/VISION.md)
for the research questions and limitations, [progress](docs/PROGRESS.md)
for current work and [agent instructions](AGENTS.md) for the WSL workflow.
