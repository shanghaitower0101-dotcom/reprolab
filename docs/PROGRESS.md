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

## Milestone 3 complete — Docker isolation and Reproducibility Engine

- Added [trusted fixtures](../fixtures/demo.py), a [Docker CLI backend](../reprolab/docker.py)
  and [two-stage audits](../reprolab/audit.py). See the [README](../REFERENCE.md#offline-docker-audit)
  for configuration, CLI examples, JSON fields and isolation limits.
- Ubuntu WSL host Python 3.12.3, Docker Engine 29.10.2 and container Python
  3.12.16 were observed. The verified local `python:3.12-slim` image returned
  ID `sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14`
  and digest `python@sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14`.
- With `REPROLAB_DOCKER_TESTS=1`, 43 tests passed in 28.373 seconds with
  no skips. These comprise the original 26 tests, eight [configuration and
  simulated infrastructure tests](../tests/test_audit.py) and nine
  [real Docker tests](../tests/test_docker_integration.py). One integration
  test shortens the real Docker client's timeout to force transport failure.
- Repeated offline installations succeeded in distinct clean containers.
  Installation exit 7 skipped execution. Execution exit 9 followed a successful
  install. Target exit 125 was distinguished from a Docker failure. Both stage
  timeouts, SIGTERM and client timeout left no matching containers. The first
  interruption test used a process listing without the required PID column.
  The corrected test passed individually and in the full run.
- In-container probes verified non-root identity, loopback-only networking,
  no effective capabilities, no new privileges, seccomp filter mode,
  read-only root, bounded writable temporary storage and no Docker socket.
  CPU, memory and process limits were inspected without stress testing.
  A final Docker inventory showed no labeled containers.
- Tests cover trusted samples only. Daemon outage and persistent removal
  failures were simulated. Hard host termination can still prevent cleanup.

## Milestone 4 complete — AssumptionBreaker

- Added [experiment orchestration](../reprolab/experiments.py), the
  [trusted controls](../fixtures/assumptions.py) and a CLI with exclusive
  JSON records. See [usage and comparison rules](../REFERENCE.md#assumptionbreaker-experiments).
- Ubuntu WSL ran `REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v`.
  All 55 tests passed in 64.127 seconds with zero skips. The original 43
  tests were preserved. The additions include eight [local tests](../tests/test_experiments.py)
  and four [real Docker tests](../tests/test_experiment_integration.py),
  bringing the total to 13 Docker integration tests.
- Two matching baselines preceded each full comparison. The sensitive fixture
  failed on changed directory, missing profile and restricted output access.
  Changing the label, time zone, input path or hash seed changed stdout.
  The control remained unchanged across the seven performed variations.
- Docker tests checked independent container IDs, unchanged isolation, cleanup,
  failure before execution and timeout followed by an unaffected trial.
  Baseline instability and infrastructure failures were simulated.
- The approved image had no second Python minor. The version variation was
  recorded as skipped in the experiments. Only its selection logic was tested
  with a simulated alternative. No cross-version result is claimed.

## Milestone 5 complete — AST guidance and diagnostics

- Added [source-only guidance](../reprolab/guidance.py) and
  [runtime rules](../reprolab/diagnostics.py). See [CLI usage and rule IDs](../REFERENCE.md#ast-guidance-and-diagnostics).
  Version 1 audit and experiment records include separate hints and findings.
- In Ubuntu WSL, `REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v`
  passed all 62 tests in 58.088 seconds with no skips. The 55 previous tests
  include 13 real Docker integrations. Seven new tests cover AST behavior,
  non-execution and diagnostic boundaries. Syntax-error continuation used a
  mocked audit backend.
- The static CLI suggested directory trials at lines 10 and 16 of
  `fixtures/assumptions.py`. Real Docker comparisons produced a directory
  failure for the sensitive program and no observed diagnostics for the
  control sharing its source. A static hint cannot identify the executed branch.

## Milestone 6 complete — JSON and HTML reports

- The [report command](../REFERENCE.md#offline-reports) reads existing local,
  audit and experiment evidence and produces matching JSON and offline HTML.
  See the [v1 schema](../REFERENCE.md#json-report-schema-v1). Raw streams stay
  in the original record. Optional output previews require review before sharing.
- The trusted sensitive fixture demonstrated a cwd execution failure, a label
  output change and a skipped Python version trial. Both generated reports
  showed the evidence paths and the separate directory hypothesis.
- Ubuntu WSL ran `REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v`.
  All 69 tests passed in 56.339 seconds with zero skips, including 13 real
  Docker integrations. Seven [report tests](../tests/test_reports.py) cover
  CLI generation, parity, sensitive output, escaping, binary evidence,
  incomplete records, invalid inputs, timeouts, skips and file protection.

## Milestone 7 complete — Controlled empirical pilot

- Wrote the [protocol](PILOT_PROTOCOL.md) before the pilot collection.
  Added the [collector](../reprolab/pilot.py) and [aggregation](../reprolab/pilot_stats.py)
  using the existing Docker comparison engine. Only trusted fixtures were used.
- Six real experiments used 54 distinct containers, including 12 baseline
  runs and 42 variations. All removals were verified. Six version slots
  were skipped. Both passes agreed on the 21 eligible pairs, with eight
  positive and 13 negative controls. See the [research report](PILOT_REPORT.md)
  for limitations and timing.
- Regenerating the [summary](pilot-summary.json) independently from private
  records and [compact observations](pilot-observations.json) gave identical
  bytes. The [quick start](../README.md#evaluator-quick-start) runs offline.
- Ubuntu WSL ran `REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v`.
  All 79 tests passed in 56.117 seconds with zero skips. The 69 existing tests
  include 13 real Docker integrations. The ten [new tests](../tests/test_pilot.py)
  exercise local aggregation, CLI errors and simulated collection behavior.
  The live pilot was separate from automated testing.

## Milestone 8 complete — Reliability hardening

- The [runner](../reprolab/runner.py) retains a bounded prefix of each stream,
  records truncation and signals the Linux process group on timeout.
  Docker transport has a separate bound. Inspected controls are checked before
  startup, interpreter versions are probed and uncertain creation triggers
  delayed cleanup checks. Invalid stage evidence cannot establish success.
- Comparisons require complete evidence. Reports distinguish missing fields
  from null timeout exits, flag contradictions and handle overlapping redactions.
  Static guidance tracks scoped aliases and shadowing. Docker preflight errors
  during pilot collection now return 125.
- Checked the protocol hash, trial order and baseline identities. Replayed the
  original private records and published observations through the CLI without
  recollecting the pilot. Both produced the same [published summary](pilot-summary.json)
  byte for byte, SHA-256
  `3c11e4c6880c8db6bf1a4fde4750858094bc134c6eefa98d431778cb6a93c59e`.
  All 21 eligible pairs and three skipped pairs remain unchanged. Both original
  timeout findings retained observed status in JSON and HTML.
- Ubuntu WSL ran `REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v`.
  All 102 tests passed in 71.989 seconds with no skips, including 14 real Docker
  tests. The suite exercises large dual-stream output, descendant termination,
  timeout reporting, malformed evidence and isolation. Delayed creation and
  mismatched alternate interpreter versions were simulated.

The approved image still has only one Python minor. Detached processes can
escape local group cleanup. Docker outages can prevent verified removal.
Redaction remains best effort. Independent sampling and execution of untrusted
repositories remain outside the verified scope.

## Milestone 9 — Project infrastructure complete, independent study pending

- Added [reviewed local projects](PROJECTS.md) to the existing audit and
  experiment commands. The configuration selects files, setup, execution,
  environment, cwd, tighter resource ceilings, trial parameters and optional
  predictions. The CLI requires explicit review acknowledgment.
- A bounded snapshot and per-file hashes go through Docker stdin into fresh
  containers. Transfer verification precedes installation. No host project
  execution, bind mounts, image pulls or additional dependencies are needed.
  Reports include project identity, hashes and expectation assessments.
- The [multi-file demo](../examples/ledger.json) installed offline and ran
  successfully. Two matching baselines preceded seven trials. Four were
  unchanged, two changed output and one failed when output permissions were
  restricted, as predicted. The version trial was skipped. The separate audit
  and experiment used ten distinct containers with verified cleanup. The
  minimal example and the selected environment trial also ran successfully.
- The [independent protocol](PROJECT_EVALUATION.md) remains separate from
  the original study. No locally available project met the provenance and
  prior review requirements. Zero independent projects were evaluated.
  Neither demo counts toward the intended sample of three to five.
- Historical raw and compact inputs both reproduced the published pilot
  summary byte for byte, with 21 of 24 pairs eligible. No historical artifact
  changed. Cross-version behavior and generalization remain unverified.
- In Ubuntu WSL, `REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v`
  passed all 118 tests in 109.636 seconds with zero skips. All 102 earlier
  tests remain. The 16 additions include [11 local checks](../tests/test_projects.py)
  and [five real Docker tests](../tests/test_project_integration.py), bringing
  Docker integration coverage to 19 tests. The documented project commands
  also generated fresh JSON and HTML in temporary storage.

## Independent evaluation preparation

- [Screening plan 01](../evaluation/README.md) proposes Pyflakes, pyjson5 and
  python-qrcode. Configuration checks passed. A second read matched all 36
  upstream file hashes. Static checks covered syntax, file sizes and content
  filters. No upstream code or installer was executed. Local snapshot approval,
  baseline checks and both measurement passes remain pending.

## Independent evaluation 01 complete · 2026-12-28 UTC

- All 36 manifest entries matched the three commit-pinned releases.
  Reviewed files and raw execution evidence remain private outside Git.
  No host target execution or upstream installer was used.
- [Measured results](INDEPENDENT_EVALUATION.md) cover three successful initial
  audits, 12 stable experiment baselines and 18 trials. All nine pairs
  matched their predictions in both orders. The two lint sensitivities and
  one source-tree discovery limitation establish no portability defect.
  All 33 distinct containers were removed. [Sanitized JSON](independent-results.json)
  contains fingerprints, paired results and timing residuals.
- Ubuntu WSL ran `REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v`.
  All 118 tests passed in 91.253 seconds, including 19 Docker integrations
  with no skips. The final label inventory was empty. Both historical
  pilot replays matched the published summary byte for byte.

## Milestone 10 — Release preparation

- Built the 0.1.0 source distribution and wheel in temporary Ubuntu WSL
  environments. Installed the wheel outside the checkout. Verified the
  console script, module entry point, packaged inputs, trusted fixture audit
  and Word ledger experiment. The runtime has no third-party dependencies.
- The [demo report](../examples/reports/ledger.html) and [paired JSON](../examples/reports/ledger.json)
  came from one installed CLI run with previews disabled. Two successful
  baselines agreed. Seven trials matched predictions, including an expected
  write failure. The second interpreter was unavailable. All nine executed
  runs reported verified transfers and absent containers.
- Python 3.12.3 ran `REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v`.
  All 125 tests passed in 93.176 seconds, including 19 Docker integrations,
  with no skips. Raw and compact historical inputs each reproduced the
  published pilot summary byte for byte. No research data changed.
- The [workflow](../.github/workflows/ci.yml) defines ordinary tests,
  distribution verification and Docker integrations. Hosted CI and the
  additional interpreter versions have not been verified locally.
- The local history review found historical checkout paths and personal
  commit metadata. A pattern scan found no apparent live credentials or
  raw audit records. This cannot guarantee their absence. Review disclosure
  before publication and configure private reporting. No release has been published.
- Adopted the [MIT License](../LICENSE) for ReproLab and declared it in
  the package metadata for source and wheel distributions.
