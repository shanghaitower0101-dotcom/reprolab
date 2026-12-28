# ReproLab

ReproLab is a local command-line tool being developed to investigate whether a
Python project runs in a clean Linux environment and which environmental
conditions affect its behavior.

**Milestone 9 complete for three reviewed source snapshots.**
Inspect Python syntax, audit reviewed local projects or bundled fixtures,
compare fresh Docker runs and reproduce the controlled pilot.
The [research report](docs/PILOT_REPORT.md) covers one synthetic source file.
Remote repositories and untrusted code remain outside scope.

## Evaluator quick start

Use Python 3.12 from the project root in Ubuntu WSL. No package installation
is needed. Choose new filenames on subsequent runs. The first three commands
work without Docker and verify the published statistics byte for byte.

```bash
python3 -m reprolab analyze fixtures/assumptions.py
python3 -m reprolab pilot summarize docs/pilot-observations.json --output regenerated.json
cmp docs/pilot-summary.json regenerated.json
```

With the [approved local Docker image](#offline-docker-audit), compare the
working-directory and profile changes, then open `demo.html` locally.

```bash
python3 -m reprolab experiment fixtures/sensitive.json --only cwd --only unset --record demo.json
python3 -m reprolab report demo.json --json demo-report.json --html demo.html
```

The CLI also supports [local execution](#local-command-line) with baseline
records and [single Docker audits](#offline-docker-audit) with separate
setup and execution evidence. See [verification](#run-the-tests) for the full suite.

## Reviewed local projects

Read the [configuration and review guide](docs/PROJECTS.md) before adding a
project. The bundled [Word ledger demonstration](examples/ledger.json) uses
four explicit files, offline installation and eight declared trials. From
the Ubuntu project root with the approved local image, run

```bash
out=$(mktemp -d)
python3 -m reprolab audit examples/ledger.json --trusted-project --record "$out/audit.json"
python3 -m reprolab experiment examples/ledger.json --trusted-project --record "$out/experiment.json"
python3 -m reprolab report "$out/experiment.json" --json "$out/report.json" --html "$out/report.html"
```

Review `$out/report.html` locally. The trust flag confirms your review of the
files, installation and command arguments. Only allowlisted files cross into
Docker. No target code runs on the host. Resource settings can tighten the
existing Docker limits. The project form is separate from the original
fixture configurations, which need no additional flag.

The [independent evaluation](docs/INDEPENDENT_EVALUATION.md) covered Pyflakes
3.2.0, pyjson5 0.9.25 and python-qrcode 8.2. All nine comparisons matched
the predictions in both orders. Six were unchanged. Two expected lint exits
and one source-tree import failure accounted for the other three. No
portability defect was established. This study tested selected commands
without package installation. See the [protocol](docs/PROJECT_EVALUATION.md)
and [sanitized results](docs/independent-results.json). Demo results are
excluded from both studies.

## Controlled pilot

Read the [protocol](docs/PILOT_PROTOCOL.md) for the source-based expectations,
selection, isolation, repeat policy, formulas and exclusion criteria. The
[results](docs/PILOT_REPORT.md) include 21 eligible pairs and three skipped
Python version pairs. These controls measure comparison behavior on the
bundled examples. They do not estimate real-world project failure rates.

To repeat collection with the pinned image, use a **new** raw directory.
The collector refuses a different image identity and never pulls. It writes
the manifest before the first audit, uses two passes in reversed order,
and keeps each experiment record separately. See `fixtures/wait.json` for
the timeout control. The local `.pilot/` directory is ignored by Git.

```bash
python3 -m reprolab pilot collect .pilot/new-run
python3 -m reprolab pilot summarize .pilot/new-run --observations .pilot/rows.json --output .pilot/results.json
python3 -m reprolab pilot summarize .pilot/rows.json --output .pilot/replayed.json
cmp .pilot/results.json .pilot/replayed.json
```

Store outputs outside the raw directory. Keep raw records private. The
[compact dataset](docs/pilot-observations.json) contains only protocol run IDs,
factor names, comparison results, equality groups and timing residuals.
Matching group numbers within one dataset represent matching evidence,
including both stages' captured bytes. Group numbers are local identifiers.
The [summary](docs/pilot-summary.json) reports scheduled slots, paired metrics
by mode and factor, exclusion reasons and timing. Undefined rates are null.

Collection stops on infrastructure or cleanup errors (exit 125) and preserves
finished records. Invalid input or existing destinations give exit 2.
Aggregation counts missing experiment files or trials as missing observations.
The raw reader checks the pinned protocol hash, trial order, effective isolation,
baseline agreement, comparison results and duplicate identities. Missing slots
remain missing. Compact observations must use a single baseline group per run
across all scored trials. Compact data can reproduce counts but cannot
authenticate the source records. New collections will have different timings.

## Offline reports

Run this trusted sample in Ubuntu WSL from the repository root with the
[Docker prerequisites](#offline-docker-audit). Choose fresh filenames.

```bash
python3 -m reprolab experiment fixtures/sensitive.json --only cwd --only env --only python-version --record sample.json
python3 -m reprolab report sample.json --json report.json --html report.html
```

The second command works offline with a saved version 1 local baseline,
audit or experiment. It never executes the recorded commands or needs Docker.
Choose either output or both. Open the self-contained HTML in a browser.
Exit 0 means generation succeeded even if the target failed. Exit 2 signals
an input or file error. Output files use exclusive creation with owner-only
permissions on Linux. A write failure can leave a partial output.

The reports omit command lines, environment maps, raw error strings and
captured text by default. Retain the original private record for the captured
bytes. Add `--preview` to include up to 2,000 characters per nonempty
stream, with invalid UTF-8 bytes escaped. Previews mask explicit environment
values and common credential assignments together. Overrides shorter than
four characters match whole tokens. A short value under a recognized
credential name suppresses the stage previews. Streams cut by the capture
limit have no preview, because a secret may be incomplete. Redaction is best effort and can
miss arbitrary secrets or mask ordinary text. Review free text, hashes and
previews before sharing. HTML escapes record text and uses no scripts.

### JSON report schema v1

Both outputs use the same ordered data. Missing scalar evidence is null or
marked unknown. A missing stream differs from zero captured bytes. Unsupported
versions, invalid JSON and malformed structural fields produce CLI errors.

| Field | Type and meaning |
| --- | --- |
| `kind`, `schema_version` | String `report`, integer 1 |
| `source_kind`, `source_sha256` | Baseline, audit or experiment and SHA-256 of original file bytes |
| `outcome`, `baseline_check` | Overall result and optional repeated baseline finding. Experiment completion can include failed trials. |
| `output_previews` | Boolean indicating preview mode |
| `runs[]` | Source reference, outcome and ordered stages. Docker runs include image ID, digest and cleanup status. |
| `runs[].stages[]` | Reference, recorded status, outcome, integer exit code, duration and timeout in seconds, reason and stdout/stderr objects |
| `stdout`, `stderr` | Byte count and SHA-256 of retained bytes, `capture_truncated`, optional preview and preview-only `truncated` flag, or a decoding error |
| `trials[]` | Reference, ID, factor, comparison finding, skip reason and changed field names in execution order |
| `diagnostics[]` | Rule ID, status, optional trial, observation, hypothesis, suggestion and evidence paths. Missing references mark a finding inconclusive. |
| `guidance[]` | Static rule ID, line, suggested trial, observation and suggestion where available |
| `project` | Reviewed projects only. Declared name, version and provenance, manifest and configuration hashes, limitations |

Project trials add `expected` and `assessment`. Project runs also include
`transfer_verified`. The private source record retains the individual file
hashes. A matching prediction can include an intentional execution failure.

References use source fields and zero-based indices, for example
`trials[0].audit.execute.exit_code`. The root baseline uses `$`.
Reports treat an explicit null timeout exit code as present. Contradictory
stage results and unsupported comparisons are marked inconclusive. The source
hash identifies the input bytes and cannot authenticate a record.

## AST guidance and diagnostics

From the project root in Ubuntu WSL, inspect a trusted UTF-8 file locally.
The first command only parses source. The second runs the suggested Docker
trial and requires a fresh record path.

```bash
python3 -m reprolab analyze fixtures/assumptions.py
python3 -m reprolab experiment fixtures/sensitive.json --only cwd --record cwd-check.json
```

`analyze` emits JSON on stdout and exits 0 on parse success, 1 on a parse
error or 2 on a usage or file error. It never imports or executes the input.
Audits and experiments also parse their fixture and add optional top-level
`analysis` and `diagnostics` fields to version 1 records. A parse error
is recorded and leaves the trusted execution workflow in control of its
own outcome. Hints never change the experiments selected or their results.

| Rule | Evidence and interpretation |
| --- | --- |
| AST001 | A literal relative path in `open` or a direct pathlib file operation suggests `cwd`. |
| AST002 | The parser could not construct a tree. Check the reported message and line. |
| RUN001 / RUN002 | An install or execution stage failed or timed out, respectively. |
| RUN003 | Interruption, infrastructure or cleanup prevented a reliable audit conclusion. |
| EXP001 / EXP002 | Baseline or trial evidence is inconclusive, including skipped trials. |
| EXP003 / EXP004 / EXP005 | Execution failed, timed out or changed output against matching successful baselines. |
| EXP006 | A project trial was unchanged despite a declared expectation of a difference. |

Runtime entries link to evidence by field path in the same record, including
zero-based trial indices. Each includes an observation and a suggested next
check. Possible explanations are labeled `hypothesis`. Unchanged trials
retain their comparison evidence without generating a diagnostic.

The parser checks the whole file, including functions that never run. It
tracks local aliases, parameters and nested scopes, conservatively skipping
ambiguous imports and comprehensions. It cannot resolve dynamic paths,
arbitrary wrappers or all name bindings.
For example, both control programs share a source file with relative reads.
Only the sensitive program failed in the verified directory trial. A single
variation cannot establish the cause or prove a defect.

## AssumptionBreaker experiments

Use the [offline Docker prerequisites](#offline-docker-audit) below. From the
repository root in Ubuntu WSL, choose a new output file for each run.

```bash
python3 -m reprolab experiment fixtures/sensitive.json --record sensitive-results.json
python3 -m reprolab experiment fixtures/robust.json --only cwd --only unset --record control.json
```

For fixtures omit `--only` for all variations. Projects default to the declared
subset. Repeated selections run once in the order
requested. The [fixtures](fixtures/assumptions.py) share a setup step that
creates local settings and two files with identical content. Both use an
absolute script path so a directory change still launches the same program.
The sensitive program reads relative settings, requires a profile, writes a
report and prints environment-dependent values. The control finds settings
beside its script, uses a default profile and reads the selected input.

| ID | Execution baseline | Single change |
| --- | --- | --- |
| `cwd` | `/tmp` | Start in empty `/tmp/other` |
| `unset` | `REPROLAB_PROFILE=default` | Remove the variable |
| `env` | `REPROLAB_LABEL=blue` | Set it to `green` |
| `timezone` | `TZ=UTC0` | Set `TZ=JST-9` (UTC+09) |
| `path` | `REPROLAB_INPUT=/tmp/input.txt` | Select `/tmp/sample café.txt` |
| `permissions` | `/tmp/output` mode 0700 | Set mode 0500 |
| `hash-seed` | `PYTHONHASHSEED=1` | Set it to 2 |
| `python-version` | Image Python via `/usr/local/bin/python` | Select another available Python minor or record a skip |

The version check looks for other versioned Python 3.10–3.15 executables on
the image PATH. It probes their reported versions, rejects aliases to the
same minor and checks the selected version through the execution PATH before
launch. It applies to commands starting with `python` or `python3`
using a private directory of interpreter links. The approved image provided
only Python 3.12 during verification. No additional image or interpreter
is downloaded. The path trial combines spaces and Unicode in one pathname,
so it cannot distinguish their individual effects.

### Comparing evidence

The [engine](reprolab/experiments.py) reads the trusted config and fixture
once, pins the first audit's image ID and repeats a successful baseline once.
Each baseline and trial runs setup and execution in its own container under
the same isolation controls. The selected change applies only to execution.
Both baselines must succeed and agree. A failed or unstable baseline skips
the variations. An interruption, infrastructure error or cleanup failure
stops further work and preserves the remaining selections as skipped.

The comparison checks stage status, exit code, errors and both byte streams
using their canonical Base64 representations. Missing, invalid or truncated
stage evidence makes comparisons inconclusive, even for identical prefixes.
An inconclusive baseline repeat blocks trials. Comparison ignores durations and
unique container identifiers. The findings are observations for the tested
commands. Two matching baselines cannot rule out intermittent behavior.

| Finding | Interpretation |
| --- | --- |
| `unchanged` | Compared evidence matched |
| `changed_output` | Execution succeeded with different output |
| `execution_failure` | Execution failed after a successful baseline |
| `timeout` | Execution exceeded its deadline |
| `inconclusive` | Setup evidence or runtime controls differed, or execution was interrupted |
| `infrastructure_failure` | Docker or cleanup failed |
| `skipped` | No trial was run. See its reason |

The required JSON record uses `kind=experiment` and `schema_version=1`.
`baseline`, `baseline_repeat` and each performed trial's `audit` embed
[audit evidence](#audit-results), including image identity and cleanup.
`execute.context` contains the execution directory, output mode, interpreter
and controlled environment settings. A null environment value means removal.
`baseline_check` and each trial identify changed fields. Each trial includes
its ID, description, factor, baseline reference and values. Avoid secrets
in commands or output. A difference alone does not establish a defect.

CLI exit 0 means the comparison finished, including observed differences
and unavailable variations. Exit 1 indicates a failed or unstable baseline,
2 a configuration or record error, 125 infrastructure or cleanup failure
and 130 interruption. Existing record paths are refused.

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

In fixture mode only the specified image tag and bundled [demo.py](fixtures/demo.py) or
[assumptions.py](fixtures/assumptions.py) are accepted. The fixture name
is relative to ReproLab's fixtures directory.
Both commands are argument arrays run directly in `/tmp`. Each timeout must
be positive and at most 300 seconds. The only optional key is
`max_output_bytes`, an integer from 0 through 1048576 per stream per stage
(default 1048576). This limit also applies to experiment configurations.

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
  swap and 64 processes. Before startup the backend checks the inspected
  configuration against the expected controls. Differences stop the audit.
  The host rejects malformed stage responses or truncated Docker transport.
- Stage timeouts run inside the container. The host allows another ten seconds
  for Docker transport. A failed client triggers forced container removal,
  including volumes. ReproLab checks all containers with the audit label,
  retries if needed and reports `absent`, `failed` or `not_required`. When
  creation is uncertain, it polls for the unique label before removal.
- A finite PID 1 lifetime (both timeouts plus 90 seconds) and automatic removal
  provide a fallback for started containers. A killed host process, daemon
  outage or interrupted creation can prevent cleanup or record writing.
  Check `docker ps -a --filter label=reprolab.audit` for leftovers.
- **Trusted inputs only.** Docker shares a kernel and daemon access is highly
  privileged. Commands can change shared temporary state within an audit.
  Captured prefixes are held in memory. These controls cannot establish safety for
  arbitrary repositories, and a successful sample run cannot prove general
  reproducibility. The image tag may change between audits. Compare recorded IDs.

## Local command line

Run from the project root in Ubuntu WSL with Python 3.12. No installation
is required. Choose a fresh record filename for each run.

```bash
python3 -m reprolab run --help
python3 -m reprolab run --cwd /tmp --env MODE=demo --env LABEL="two words" \
  --timeout 5 --max-output-bytes 4096 --record baseline.json -- python3 -c 'import os; print(os.getcwd(), os.environ["LABEL"])'
```

Everything after the first `--` is passed directly as the command and its
arguments. Quote spaces in your invoking shell. Repeat `--env KEY=VALUE`
as needed. Empty values and additional equals signs are preserved. The last
assignment for each key wins. The summary displays escaped output and warns
about truncated streams. To try a small limit without creating files, run
`python3 -m reprolab run --max-output-bytes 4 -- python3 -c 'print("abcdef")'`.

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
| `max_output_bytes` | Retained bytes per stream, default 1048576, local range 0–16777216 |
| `stdout_truncated`, `stderr_truncated` | True when bytes were discarded because of the limit |

The three capture fields also appear in new Docker target results. Older v1
records without them remain readable. A truncated stream contains a prefix.
Its byte count and hash describe only that prefix. Timeout output is always
partial and the flags describe limit-related loss only.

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

`run_command(command, *, timeout=30.0, cwd=None, env=None, max_output_bytes=1048576)` takes a list of
strings, executable first. The timeout must be positive and at most
2,147,483.647 seconds to fit Linux poll's millisecond limit.
Invalid types raise `TypeError`. An empty
list, empty executable, embedded null byte or invalid numeric timeout raises
`ValueError`. Pass a text path or `Path` for `cwd` and a string mapping
for `env`. Empty paths, empty keys, keys containing `=` and embedded nulls
are invalid. The child gets a copy of the parent environment with the
overrides applied. The parent directory and environment stay unchanged.

The frozen `ExecutionResult` records the following fields.

| Field | Meaning |
| --- | --- |
| `command` | Tuple containing the executable and arguments |
| `status` | `completed`, `timeout` or `launch_error` |
| `stdout`, `stderr` | Separate raw byte streams, including any output captured before timeout |
| `exit_code` | Actual return code for completed processes, otherwise `None` |
| `duration_seconds` | Monotonic elapsed time including launch and cleanup |
| `error` | Operating system error message for launch failures, otherwise `None` |
| `max_output_bytes`, `stdout_truncated`, `stderr_truncated` | Per-stream capture limit and loss indicators |

A nonzero return code still counts as completed. Commands run directly with
no shell, inherit the directory and environment by default, and receive EOF on
standard input. The Linux runner drains both pipes even after reaching the
limit. On timeout it signals the new process group and reaps the direct child.
Descendants that leave the group can survive. Launch and cleanup can take
elapsed time beyond the timeout. This runner provides no isolation.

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

The [verified run](docs/PROGRESS.md) passed all 118 tests, including 19
real Docker tests. The integration suite uses trusted fixtures, the multi-file
demo and local probes.

## Why build it?

A script might find its configuration when launched from its project directory
and fail when launched from elsewhere. A successful run on the author's machine
leaves that dependency invisible. ReproLab aims to make such differences easy
to reproduce and inspect.

## Architecture

- The **Reproducibility Engine** attempts installation and execution in
  a fresh container and records where either step fails.
- **AssumptionBreaker** checks baseline stability and changes one condition
  at a time, such as the working directory or an environment variable.

Both engines use the same execution records. Rule-based diagnostics
link findings to those records and distinguish observations from possible
explanations. The long-term goal is an empirical study of reproducibility
across open-source Python projects.

## Where to start

See the [roadmap](docs/ROADMAP.md) for acceptance criteria, the [vision](docs/VISION.md)
for the research questions and limitations, [progress](docs/PROGRESS.md)
for current work and [agent instructions](AGENTS.md) for the WSL workflow.
