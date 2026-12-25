# ReproLab

ReproLab is a local command-line tool being developed to investigate whether a
Python project runs in a clean Linux environment and which environmental
conditions affect its behavior.

**Milestone 3 complete.** Run local commands or audit a trusted Python fixture
in a fresh Docker container. General repository audits remain out of scope.

## Offline Docker audit

From the repository root in Ubuntu WSL, use Docker Desktop's Linux daemon
and the approved local `python:3.12-slim` image. Check both before running.
ReproLab never pulls images. Use a fresh record path for each command.

```bash
docker version
docker image inspect python:3.12-slim --format '{{.Id}} {{json .RepoDigests}}'
python3 -m reprolab audit fixtures/success.json --record success.json
python3 -m reprolab audit fixtures/install-failure.json --record install-failure.json
python3 -m reprolab audit fixtures/execution-failure.json --record execution-failure.json
python3 -m reprolab audit fixtures/timeout.json --record timeout.json
```

Review the configuration as executable code. The six required keys are
shown in [success.json](fixtures/success.json).

```json
{
  "image": "python:3.12-slim",
  "fixture": "demo.py",
  "install": ["python", "fixture.py", "install"],
  "execute": ["python", "fixture.py", "run"],
  "install_timeout": 30,
  "execute_timeout": 10
}
```

Only the specified image tag and bundled [demo.py](fixtures/demo.py) are
accepted. The fixture name is relative to ReproLab's fixtures directory.
Both commands are argument arrays run directly in `/tmp`. Each timeout must
be positive and at most 300 seconds. No extra configuration keys are allowed.

The [audit engine](reprolab/audit.py) checks the daemon and resolves the tag
to a local image ID and repository digest. The [Docker backend](reprolab/docker.py)
creates a uniquely labeled container by ID with pulls disabled. It transfers
the fixture as `/tmp/fixture.py` and sends the standard-library runner to
Python via Docker exec. No host paths are mounted. Both stages use the same
container. The success fixture builds a small wheel, installs it with the
image's pip using `--no-index --no-deps`, and imports it from `/tmp/site`.
An exclusive marker and a check for prior installation detect reused storage.

### Audit results

| CLI exit | Audit outcome |
| --- | --- |
| 0 | `success` |
| 1 | `install_failed` or `execute_failed`, including target launch errors |
| 2 | Invalid configuration, arguments or record file error |
| 124 | `install_timeout` or `execute_timeout` |
| 125 | `infrastructure_error` or `cleanup_failed` |
| 130 | `interrupted` during the audit |

The required `--record` file uses exclusive creation. Audit JSON has
`kind: "audit"` and `schema_version: 1`. It records the host, Docker server,
image identity, fixture hash, container name and ID, working directory,
requested isolation arguments and inspected settings when available.
`container_runtime` describes the Python interpreter probed in the container.
Other commands may use different runtimes.

`install` and `execute` include command, timeout and status. Target results
include exit code, duration, error and Base64 streams as in baseline records.
Execution is skipped with a reason unless installation exits zero. Docker
transport failures do not supply a target exit code. The top level records
elapsed time, error, outcome and cleanup. A cleanup failure preserves
`prior_outcome`. Commands and captured streams can expose secrets.

### Isolation and cleanup

- The container has loopback only, UID/GID 65534, all capabilities dropped,
  no new privileges and Docker's default security profiles. Its root is
  read-only. Disposable storage includes a 96 MiB noexec tmpfs at `/tmp`
  and 8 MiB shared memory. Limits are one CPU, 256 MiB memory with no extra
  swap and 64 processes.
- Stage timeouts run inside the container. The host allows another ten seconds
  for Docker transport. A failed client triggers forced container removal,
  including volumes. ReproLab checks all containers with the audit label,
  retries if needed and reports `absent`, `failed` or `not_required`.
- A finite PID 1 lifetime (both timeouts plus 90 seconds) and automatic removal
  provide a fallback for started containers. A killed host process, daemon
  outage or interrupted creation can prevent cleanup or record writing.
  Check `docker ps -a --filter label=reprolab.audit` for leftovers.
- **Trusted inputs only.** Docker shares a kernel and daemon access is highly
  privileged. Commands can change shared temporary state within an audit.
  Output is buffered in memory. These controls cannot establish safety for
  arbitrary repositories, and a successful sample run cannot prove general
  reproducibility. The image tag may change between audits. Compare recorded IDs.

## Local command line

Run from the project root in Ubuntu WSL with Python 3.12. No installation
is required. Choose a fresh record filename for each run.

```bash
python3 -m reprolab run --help
python3 -m reprolab run --cwd /tmp --env MODE=demo --env LABEL="two words" \
  --timeout 5 --record baseline.json -- python3 -c 'import os; print(os.getcwd(), os.environ["LABEL"])'
```

Everything after the first `--` is passed directly as the command and its
arguments. Quote spaces in your invoking shell. Repeat `--env KEY=VALUE`
as needed. Empty values and additional equals signs are preserved. The last
assignment for each key wins. The summary displays escaped output.

| CLI exit | Meaning |
| --- | --- |
| 0 | Target exited successfully or help was displayed |
| 1 | Target returned nonzero or was terminated by a signal |
| 2 | Usage, validation or record file error |
| 124 | Timeout |
| 125 | Launch failure, including a missing or unusable working directory |

## Baseline JSON version 1

`--record FILE` is optional. Relative paths use ReproLab's starting directory
even when the child uses another directory. Existing paths are refused before
launch and exclusive creation prevents overwriting a file created during the
run. The parent folder must exist. A write failure after execution gives CLI
exit 2 and may leave a partial file.

**Sensitive data:** Commands, explicit overrides and captured streams can
contain secrets. Review records and terminal output before sharing. Base64
is reversible. The writer requests owner-only file permissions and omits
inherited environment variables, though the child may print them.

| JSON field | Contents |
| --- | --- |
| `schema_version` | Integer 1 |
| `command` | Array of the exact argument strings including the executable |
| `cwd` | Resolved absolute working directory, or intended path on launch failure |
| `env_overrides` | Object containing only explicitly assigned names and values |
| `timeout_seconds` | Configured timeout, default 30 |
| `host` | ReproLab's Python executable, implementation and version, OS system, release and machine |
| `target_runtime` | Always null. The target runtime is not probed |
| `status`, `exit_code`, `duration_seconds`, `error` | Execution result fields below, with JSON null for absent values |
| `stdout_base64`, `stderr_base64` | Base64 strings containing the exact captured bytes |

Read a record from the same directory with Python.

```python
import base64
import json
from pathlib import Path

record = json.loads(Path("baseline.json").read_text(encoding="utf-8"))
stdout = base64.b64decode(record["stdout_base64"], validate=True)
```

A baseline documents one attempt. Host metadata cannot establish the
target's runtime, dependencies, filesystem state or complete reproducibility.

## Run a trusted program

From the repository root in Ubuntu, use Python 3.12 and the standard library.

```python
import sys
from reprolab.runner import run_command

result = run_command([sys.executable, "-c", "print('hello')"], timeout=5)
print(result.status, result.exit_code, result.stdout)
```

`run_command(command, *, timeout=30.0, cwd=None, env=None)` takes a list of
strings, executable first. The timeout must be positive and at most
2,147,483.647 seconds to fit Linux poll's millisecond limit.
Invalid types raise `TypeError`. An empty
list, empty executable, embedded null byte or invalid numeric timeout raises
`ValueError`. Pass a text path or `Path` for `cwd` and a string mapping
for `env`. Empty paths, empty keys, keys containing `=` and embedded nulls
are invalid. The child gets a copy of the parent environment with the
overrides applied. The parent directory and environment stay unchanged.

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
no shell, inherit the directory and environment by default, and receive EOF on
standard input. Output is buffered in memory. On timeout, the runner kills
and waits for the direct child only. Launch and cleanup can take elapsed time
beyond the timeout. This runner provides no isolation.

## Run the tests

From PowerShell, run the suite inside Ubuntu WSL.

```powershell
wsl.exe -d Ubuntu --cd /home/nishkarsh/projects/reprolab -- bash -lc "python3 -m unittest discover -s tests -v"
```

The default suite skips Docker integration. To include real containers, use
the following command. Docker or image availability failures then fail tests.

```powershell
wsl.exe -d Ubuntu --cd /home/nishkarsh/projects/reprolab -- bash -lc "REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v"
```

The [verified run](docs/PROGRESS.md) passed all 43 tests, including nine
real Docker tests. The integration suite uses only the trusted fixture and
local probes.

## Why build it?

A script might find its configuration when launched from its project directory
and fail when launched from elsewhere. A successful run on the author's machine
leaves that dependency invisible. ReproLab aims to make such differences easy
to reproduce and inspect.

## Planned approach

- The **Reproducibility Engine** attempts installation and execution in
  a fresh container and records where either step fails.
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
