# ReproLab

ReproLab is a planned local command-line tool for investigating whether a
Python project runs in a clean Linux environment and which environmental
conditions affect its behavior.

**Status — Milestone 1 complete.** A Python process runner is available for
trusted local programs. The CLI and repository audits are planned.

## Run a trusted program

From the repository root in Ubuntu, use Python 3.12 and the standard library.

```python
import sys
from reprolab.runner import run_command

result = run_command([sys.executable, "-c", "print('hello')"], timeout=5)
print(result.status, result.exit_code, result.stdout)
```

`run_command(command, *, timeout=30.0)` takes a list of strings, with the
executable first and each argument in its own element. The timeout is a
positive finite number of seconds. Invalid types raise `TypeError`. An empty
list, empty executable, embedded null byte or invalid numeric timeout raises
`ValueError`.

The frozen `ExecutionResult` records seven fields.

| Field | Meaning |
| --- | --- |
| `command` | Tuple containing the executable and arguments |
| `status` | `completed`, `timeout` or `launch_error` |
| `stdout`, `stderr` | Separate raw byte streams, including any output captured before timeout |
| `exit_code` | Actual return code for completed processes, otherwise `None` |
| `duration_seconds` | Monotonic elapsed time including launch and cleanup |
| `error` | Operating system error message for launch failures, otherwise `None` |

A nonzero return code still counts as completed. Commands run directly with
no shell, inherit the current directory and environment, and receive EOF on
standard input. Output is buffered in memory. On timeout, the runner kills
and waits for the direct child only. Launch and cleanup can take elapsed time
beyond the timeout. This runner provides no isolation.

## Run the tests

From PowerShell, run the suite inside Ubuntu WSL.

```powershell
wsl.exe -d Ubuntu --cd /home/nishkarsh/projects/reprolab -- bash -lc "python3 -m unittest discover -s tests -v"
```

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

See the [roadmap](docs/ROADMAP.md) for acceptance criteria, the [vision](docs/VISION.md)
for the research questions and limitations, [progress](docs/PROGRESS.md)
for current work and [agent instructions](AGENTS.md) for the WSL workflow.
