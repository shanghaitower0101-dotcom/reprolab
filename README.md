# ReproLab

**Find out which environmental changes affect a Python command.** ReproLab
runs reviewed projects in fresh Linux containers, checks that the baseline
repeats, then changes one condition at a time. Each finding links back to
execution evidence.

[Quick start](#evaluator-quick-start) · [Sample report](#offline-reports) ·
[Evaluation](#independent-evaluation) · [CLI reference](REFERENCE.md) ·
[Security](SECURITY.md)

A program can exit successfully twice and produce different results. In the
bundled word counter, changing only the time zone moved the report timestamp
from **00:00** to **09:00**. The word counts stayed identical. Whether this
matters depends on whether the report promises UTC or local time.

## Evaluator quick start

Start in a trusted checkout on Linux or Ubuntu WSL2 with Python 3.12.
The runtime uses only the standard library. Try this offline check without
installing anything or starting Docker.

```bash
out=$(mktemp -d)
python3 -m reprolab --version
python3 -m reprolab pilot summarize docs/pilot-observations.json --output "$out/summary.json"
cmp docs/pilot-summary.json "$out/summary.json"
```

```text
reprolab 0.1.0
Eligible pairs: 21 / 24
```

A successful `cmp` prints nothing. This replays saved observations without
running the original programs.

### Install the CLI

Use a fresh virtual environment with pip. On Python installations with
venv and ensurepip, create and activate one with `python3 -m venv .venv`
and `source .venv/bin/activate`. If those tools are missing, use a
pre-provisioned environment or run `python3 -m reprolab` from the checkout.
Installation from the checkout may fetch the Hatchling build backend.

```bash
python3 -m pip install .
reprolab --help
```

### Run the Word ledger demo

Use a working Linux Docker daemon and a local, trusted `python:3.12-slim`
image. ReproLab never pulls an image. If inspection fails, provision the
approved image before continuing. Review the [configuration](examples/ledger.json),
[installer](examples/ledger/install.py), [CLI](examples/ledger/app/main.py),
[counter](examples/ledger/app/words.py) and [input](examples/ledger/data/notes.txt)
before confirming trust. With the environment active, run from any directory.

```bash
docker version
docker image inspect python:3.12-slim --format '{{.Id}} {{json .RepoDigests}}'
data=$(reprolab resources)
out=$(mktemp -d)
reprolab experiment "$data/examples/ledger.json" --trusted-project --record "$out/experiment.json"
reprolab report "$out/experiment.json" --json "$out/ledger.json" --html "$out/ledger.html"
```

Open `$out/ledger.html` locally. Keep `experiment.json` private. Use a fresh
directory for each run. An excerpt from the installed CLI on the verified image follows.

```text
Baseline: success
Baseline repeat: unchanged
cwd              unchanged                 (expected unchanged, as_expected)
unset            unchanged                 (expected unchanged, as_expected)
env              changed_output           execute.stdout_base64 (expected changed_output, as_expected)
timezone         changed_output           execute.stdout_base64 (expected changed_output, as_expected)
```

## Offline reports

[HTML report](examples/reports/ledger.html) · [Matching JSON](examples/reports/ledger.json)
· [Report schema and privacy](REFERENCE.md#json-report-schema-v1)

Download the HTML file and open it offline. This preview groups the eight
declared trials from the same demonstration.

| Change | Prediction | Observation | Assessment |
| --- | --- | --- | --- |
| Working directory, unset style, Unicode input path, hash seed | Unchanged | Unchanged in all four | As expected |
| Style override, time zone | Different output | Stdout changed in both | As expected |
| Remove output directory write permission | Execution failure | Exit 1 | As expected |
| Python minor version | None | No second minor available | Skipped |

A completed experiment can include an expected failure. The report flags
unexpected differences for review and separates observations, hypotheses
and recommendations. The sample omits commands, environment maps and stream
previews. Raw records preserve bounded output and explicit truncation flags.

## Architecture

```mermaid
flowchart TD
    A[Reviewed Python inputs] --> B[Static AST guidance]
    A --> C[AssumptionBreaker]
    C -->|Two baselines then individual trials| D[Reproducibility Engine]
    A -->|Single audit| D
    D --> E[Fresh Docker container]
    E --> F[Install then execute]
    F --> G[Private JSON evidence]
    H[Trusted local run] --> G
    G --> I[Evidence-based diagnostics]
    B --> J[Offline HTML and JSON reports]
    I --> J
```

### AssumptionBreaker experiments

The [comparison engine](REFERENCE.md#assumptionbreaker-experiments) checks
stage results, exits and captured bytes before varying the directory,
variables, time zone, path, permissions, hash seed or interpreter. A failed
or unstable baseline blocks the trials. Missing or truncated evidence limits
what can be concluded. See [comparison rules](REFERENCE.md#comparing-evidence).

| Command | Purpose |
| --- | --- |
| [`run`](REFERENCE.md#local-command-line) | Capture a trusted local process with a deadline and bounded streams. No isolation. |
| [`audit`](REFERENCE.md#offline-docker-audit) | Separate setup failures from execution failures and verify cleanup. |
| [`experiment`](docs/PROJECTS.md) | Compare fresh runs and check predictions for a reviewed snapshot. |
| [`analyze`](REFERENCE.md#ast-guidance-and-diagnostics) | Suggest working-directory checks without importing the input. |
| [`report`](REFERENCE.md#offline-reports) | Render a saved record without executing any command in it. |
| [`pilot`](REFERENCE.md#controlled-pilot) | Collect controlled observations or regenerate statistics offline. |
| `resources` | Locate the bundled demonstrations, fixtures and protocol. |

## Independent evaluation

[Study and reproduction](docs/INDEPENDENT_EVALUATION.md) ·
[Protocol](docs/PROJECT_EVALUATION.md) · [Sanitized data](docs/independent-results.json)

Three pinned source snapshots were tested in forward and reverse order.
**All nine predictions matched in both passes.** Twelve baseline runs were
stable. The study used selected source-tree commands without upstream package
installation.

| Project | Paired comparisons | Interpretation |
| --- | ---: | --- |
| Pyflakes 3.2.0 | 4 | Two unchanged. Removing or changing a configured built-in caused the expected lint exits. |
| pyjson5 0.9.25 | 3 | Directory, input path and hash seed changes left the observed results unchanged. |
| python-qrcode 8.2 | 2 | Stable across hash seeds. Changing directory prevented source-tree import. |

These observations established no portability defect. They cover the
selected commands and inputs only.

### Controlled pilot

A [separate synthetic pilot](docs/PILOT_REPORT.md) used three modes of one
fixture. Of 24 planned pairs, 21 were eligible. Thirteen were unchanged,
four changed output, three exited nonzero and one timed out. Three version
pairs were skipped. These counts describe designed controls and cannot
estimate failure rates for other projects. See the [protocol](docs/PILOT_PROTOCOL.md)
and [replay instructions](REFERENCE.md#controlled-pilot).

## Isolation and cleanup

**Use only reviewed, trusted inputs.** Docker audits run offline as a non-root
user with a read-only root, bounded temporary storage, dropped capabilities,
no host mounts and CPU, memory, process and time limits. ReproLab checks
effective settings before startup and records cleanup. Docker shares a kernel.
A daemon outage can prevent removal. Local `run` executes directly on the host.

Read the [security policy](SECURITY.md) and [isolation details](REFERENCE.md#isolation-and-cleanup).
Never put credentials into a command or configuration. Review even sanitized
reports before sharing.

## Run the tests

From the checkout, the first command skips container tests. The second
requires the Docker prerequisites above and includes the full suite.

```bash
python3 -m unittest discover -s tests -v
REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v
git diff --check
```

The [CI workflow](.github/workflows/ci.yml) separates ordinary tests,
distribution checks and real Docker integrations. See [contributing](CONTRIBUTING.md)
for the matrix and local build instructions.

## Project status

**0.1.0 · Development release preparation.** Licensed under the [MIT License](LICENSE).
Future work could evaluate additional reviewed projects, exercise alternate
Python minors and measure intermittent behavior across more repeats.

[Vision](docs/VISION.md) · [Roadmap](docs/ROADMAP.md) · [Progress](docs/PROGRESS.md)
· [Changelog](CHANGELOG.md) · [Agent instructions](AGENTS.md)
