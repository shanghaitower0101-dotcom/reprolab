# Environmental sensitivity in three controlled Python programs

**ReproLab · Empirical pilot 01**

[Protocol](PILOT_PROTOCOL.md) · [Observations](pilot-observations.json) · [Aggregate results](pilot-summary.json)

## Abstract

ReproLab executed three synthetic application modes in **54 fresh containers**.
The two passes agreed on all 21 evaluable mode–factor pairs. The detector
flagged eight designed sensitivities and left 13 negative controls unchanged.
Of the eight changes, four were successful executions with different output.
An exit-code-only check would have missed these four differences. Three
additional pairs lacked a second Python interpreter and were excluded.
This exercise evaluates measurement and repeatability on familiar controls.
It provides no estimate of reproducibility across open-source repositories.

## Research questions

1. Which environmental changes produce repeatable deviations from the baseline?
2. Does the comparison engine distinguish designed sensitivities from invariance?
3. How much elapsed time falls outside the measured setup and execution commands?

## Dataset and methodology

The sample includes every application mode of the trusted
[assumptions fixture](../fixtures/assumptions.py). The preparation helper,
packaging demo and external projects were excluded. Sensitive uses relative
settings, a required variable, a writable report directory and environmental
values in its output. Robust anchors its settings and supplies a default.
Wait polls for a profile and reaches the deadline when it is missing.

The [protocol](PILOT_PROTOCOL.md) defines expected classes from those code
paths before this collection. The collector wrote them to a local manifest
before starting any audit. The fixture was previously used for development.
There was no blinded holdout or public preregistration.

Each of six experiments began with two independent successful baseline
audits. Each available variation changed one execution factor after the same
setup in another new container. The second pass reversed mode and factor order.
An audit here prepares files and executes a program. Its install stage does
not measure dependency resolution or package installation.

The analysis unit is **one mode paired with one factor**, with two technical
repeats. Pair inclusion requires stable baselines and matching repeated
outcomes, stream bytes, statuses and exit codes. Timing differences are ignored.
Missing, skipped, unstable, inconclusive and infrastructure-affected pairs
are excluded from accuracy denominators. The version check has no assigned
ground truth. A change is a failure, timeout or successful output difference.
The endpoint is AssumptionBreaker's comparison, independent of the prose
diagnostics and AST hints.

## Experimental setup

| Component | Recorded value |
| --- | --- |
| Engine base | `45bf011` plus the Milestone 7 collector and image pin |
| Host | Ubuntu WSL2, x86-64, Python 3.12.3, Docker Engine 29.10.2 |
| Target | Linux amd64, Python 3.12.16, local `python:3.12-slim` |
| Image ID | `sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14` |
| Repository digest | `python@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14` |
| Fixture SHA-256 | `f8aa6f1afa3834bcb1003ff325e9f157975145185189789fb514c077dbae1862` |
| Deadlines | 10 s setup, 5 s sensitive and robust, 1 s wait |
| Resource limits | 1 CPU, 256 MiB memory, 64 processes, 96 MiB temporary filesystem |

The [Docker controls](../README.md#isolation-and-cleanup) included disabled
external networking, non-root execution, dropped capabilities, no new
privileges, read-only root and no host mounts. All 54 container IDs were
distinct. All 54 records confirmed removal. The final audit label inventory
was empty.

## Measured results

### Coverage and outcomes

| Observation | Technical runs | Paired units |
| --- | ---: | ---: |
| Scheduled variations | 48 | 24 |
| Python version skipped | 6 | 3 |
| Eligible | 42 | 21 |
| Successful, unchanged output | 26 | 13 |
| Successful, changed output | 8 | 4 |
| Nonzero exit | 6 | 3 |
| Timeout | 2 | 1 |
| Missing, unstable, inconclusive or infrastructure failure | 0 | 0 |

All 54 setup commands and all 12 baseline executions exited zero. Of 42
executed variations, 34 exited zero, six exited 1 and two timed out without
a completion code. Thus 46 of 54 target executions including baselines exited
zero. No skipped version slot contributed to these denominators.

### Observed sensitivity matrix

Each cell summarizes both passes. **F** means execution failure, **Δ** means
successful output change, **T** means timeout, · means unchanged and — means
unavailable. The last column divides positive comparisons by eligible pairs.

| Controlled factor | Sensitive | Robust | Wait | Detection fraction |
| --- | :---: | :---: | :---: | ---: |
| Working directory | **F** | · | · | 1/3 |
| Profile removed | **F** | · | **T** | 2/3 |
| Label changed | **Δ** | · | · | 1/3 |
| Time zone | **Δ** | · | · | 1/3 |
| Unicode path with space | **Δ** | · | · | 1/3 |
| Output directory permissions | **F** | · | · | 1/3 |
| Python hash seed | **Δ** | · | · | 1/3 |
| Python minor version | — | — | — | Undefined (0/0) |
| **Total** | **7/7** | **0/7** | **1/7** | **8/21 (38.1%)** |

### Agreement with expected labels

| Designed behavior | Flagged | Unchanged |
| --- | ---: | ---: |
| Sensitive | 8 TP | 0 FN |
| Invariant | 0 FP | 13 TN |

Precision was TP/(TP+FP) = 8/8. Recall was TP/(TP+FN) = 8/8.
The false-positive rate was FP/(FP+TN) = 0/13. The exact four-category
match was 21/21. These values describe the selected controls only.

### Timing

For 42 eligible variation audits, host audit duration minus setup and execution
durations had a median of **1,217.092 ms** and a range of **1,158.668–1,339.685 ms**.
The analysis rounds each residual to 0.001 ms before aggregation. It omits
incomplete or negative residuals without replacing them by zero. None were
omitted. This interval includes container management, Docker transport and
cleanup. It excludes report generation and does not estimate native slowdown.

## Interpretation

Removing one variable produced two distinct behaviors. Sensitive failed on
the required lookup, while Wait continued polling until timeout. Robust
provided a default. Output-only effects accounted for 4/8 detected changes.
They reflect visible program behavior, including intentional printing of
environmental values. None establishes a software defect.

## Threats to validity and limitations

- All modes share one file and prior development exposure. The expected
  classes were specified from source logic by the same development team.
  There is no independent estimate of generalization or population prevalence.
- Two passes can miss intermittency. Reversed order reduces a simple order
  effect but cannot remove host load, caching or scheduling effects.
- Byte-level equality can flag benign formatting changes. Only single-factor
  changes were tested. The path condition combines whitespace and Unicode.
- Only one Python minor was available. There was no cross-version evidence,
  external network access, untrusted code or real project sampling.
- Compact observations preserve equality groups and outcomes. Independent
  inspection of command output requires private raw records or recollection.

## Reproduction

Run from the project root in Ubuntu WSL. Choose unused output paths.
Offline regeneration requires only Python and the published observations.

```bash
python3 -m reprolab pilot summarize docs/pilot-observations.json --output regenerated.json
cmp docs/pilot-summary.json regenerated.json
```

For a fresh collection, use the approved local image above and Docker Desktop.

```bash
python3 -m reprolab pilot collect .pilot/repeat
python3 -m reprolab pilot summarize .pilot/repeat --observations .pilot/repeat-rows.json --output .pilot/repeat-summary.json
docker ps -a --filter label=reprolab.audit
```

The original raw and compact paths independently produced the same summary
SHA-256 `3c11e4c6880c8db6bf1a4fde4750858094bc134c6eefa98d431778cb6a93c59e`.
Fresh timings will vary. Compare counts separately from timing.

## Conclusion

The pipeline recovered the eight designed sensitivities and preserved the
13 negative controls across two passes. It also recorded unavailable trials
and reproduced counts offline. The next research question is whether these
observations hold on independently selected projects under suitable isolation.
