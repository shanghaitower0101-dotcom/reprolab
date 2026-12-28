# ReproLab controlled pilot · protocol 1

This protocol was written before collecting the Milestone 7 dataset.
Earlier development tests used the same source. This is an internal
repeatability and measurement check with known examples, without blinding
or independent external validation.

## Questions and design

1. Which controlled changes produce a repeatable failure, successful output
   difference or timeout relative to a stable baseline?
2. How often do AssumptionBreaker's recorded comparisons identify a designed
   sensitivity, and how often do they flag designed invariance?
3. How much measured audit time lies outside the two target commands?

The sampling frame is the three runnable application modes in
[`assumptions.py`](../fixtures/assumptions.py). Include all three. Exclude
the setup helper, unrelated packaging demonstration and external repositories.
This purposive sample contains one synthetic source file, zero sampled
real-world projects. The unit is one mode × variation pair. Two passes
are technical repeats. Neither passes nor cells are independent projects.

## Expected behavior fixed from the source

| Factor | Sensitive | Robust | Wait |
| --- | --- | --- | --- |
| cwd | failure | same | same |
| unset | failure | same | timeout |
| env | output | same | same |
| timezone | output | same | same |
| path | output | same | same |
| permissions | failure | same | same |
| hash-seed | output | same | same |
| python-version | unscored | unscored | unscored |

The sensitive mode opens a relative file, requires the profile key and
writes into the controlled directory. It prints the label, time at epoch,
input filename and a seeded string hash. Different seeds are expected to
change the hash, though collision is possible. Robust reads identical input
content, anchors settings to the script and supplies the baseline default.
Wait polls an immutable process environment while the profile is absent.
Python version is a feasibility check with no preassigned effect. Never
substitute another image. Retain all mismatches without revising this table.

## Execution and isolation review

Use the Milestone 6 engine at base revision `45bf011`, Ubuntu WSL Python
3.12.3 and local Docker Engine 29.10.2. The approved Linux amd64
`python:3.12-slim` ID and repository digest share the hexadecimal part
`d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14`.
Record the actual interpreter version and inspection metadata for each audit.
Review the [existing controls](../README.md#isolation-and-cleanup) before
collection. Require non-root offline containers, dropped capabilities,
no new privileges, read-only root, bounded temporary storage and process,
memory and CPU limits. No host mounts, secrets, new images or external inputs.
Use a fresh container per audit. Verify removal and stop collection on
infrastructure, cleanup or interruption errors. Preserve partial evidence.

Run sensitive, robust and wait sequentially, then reverse both mode and
variation order for pass two. Each mode/pass uses two matching successful
baseline audits before one audit per available variation. Use the
[documented execution settings](../README.md#assumptionbreaker-experiments)
and identical setup per mode (10 s). Execution deadlines are 5 s for
sensitive and robust and 1 s for wait. The installation stage prepares
local data files. No package installation is tested here.

## Endpoints and denominators

Plan six experiments, 48 variation slots and 24 paired cells. Report slot
counts separately from paired counts. Skip unsupported versions. Exclude
missing or incomplete evidence, unsuccessful or unstable baselines, setup
drift, interruption, infrastructure failure and inconclusive comparisons.
Reject duplicate identities or malformed records. Require agreement across
passes on baseline and variation status, exit, captured bytes and comparison
category. Ignore elapsed time for agreement. Count a disagreement as unstable.
Do not infer a negative from missing evidence.

For eligible pairs, positive means recorded execution failure, changed output
or timeout. Negative means unchanged. Against the table, count true and false
positives and negatives (TP, FP, TN, FN). Also count exact four-category
matches, so a wrong type of change cannot pass unnoticed. Detection fraction
is (TP + FP) / eligible. Precision is TP / (TP + FP), recall is TP / (TP + FN)
and false-positive rate is FP / (FP + TN). Report undefined ratios as null.
Use descriptive counts only. Do not infer population accuracy.

For eligible pairs separate execution failures, deadline expiry and successes.
Split successes into changed and identical output. For each eligible variation
audit with complete durations, subtract setup and execution seconds from
host audit seconds. Report median and range across these technical timings.
This residual includes Docker lifecycle, transport and orchestration. It
cannot isolate detector cost or quantify slowdown versus native execution.
