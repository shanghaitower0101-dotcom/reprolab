# Implementation roadmap

Each milestone ends when its acceptance criteria can be demonstrated.
Milestones 0 through 10 are implemented for the documented scope.

## 0 — Project initialisation

- All six documentation and configuration files exist, with consistent
  scope, WSL instructions, current status and next steps.
- No application code or dependency installation is required.

## 1 — Process Execution Engine

Start with the Python standard library and trusted local programs. Use a
monotonic clock for elapsed time so wall-clock adjustments cannot skew it.

- A caller supplies a program, arguments and a timeout. An argument containing
  spaces arrives intact.
- Tests verify separate stdout and stderr capture, exact zero and nonzero
  exit codes and a nonnegative duration in seconds.
- A sleeping fixture exceeds its deadline. The runner stops and waits for
  the direct child, reports a timeout and can run another command afterward.
- A missing executable produces a distinct launch error with no invented
  exit code. Document the result fields and WSL test command.

## 2 — Local CLI and baseline records

- Run a trusted fixture with a chosen working directory, environment
  overrides and timeout. Verify the parent environment stays intact.
- Save a versioned JSON record with the command, host runtime, directory,
  explicit overrides, timeout and result. Mark the target runtime unknown.
- Verify lossless stream recovery, unchanged parent state, CLI exit codes
  and refusal to overwrite existing records. See the [format](../REFERENCE.md#baseline-json-version-1).

## 3 — Docker isolation and the Reproducibility Engine

- Repeat a trusted installation and execution in fresh environments without
  carrying over artifacts. Demonstrate success, installation failure with
  execution skipped, and execution failure after successful installation.
- Record image ID and digest, inspected isolation settings, per-stage evidence
  and verified removal. Exercise both stage timeouts, client failure and interruption.
- [Verification](PROGRESS.md) passed with 43 tests including nine Docker
  integrations. [Usage and limits](../REFERENCE.md#offline-docker-audit) apply
  to trusted fixtures only. Untrusted execution remains outside scope.

## 4 — AssumptionBreaker

- Compare independent directory and variable changes against a successful
  baseline. Restore state between trials. Demonstrate a sensitive fixture
  and an unaffected control.
- Extend coverage to paths, permissions and Python versions. Record each
  change, its baseline and any skipped variations.
- [Verification](PROGRESS.md) passed with 55 tests. Seven variations ran
  against sensitive and robust fixtures. The Python version variation was
  skipped because the approved image contained one minor version. See
  [CLI usage and limits](../REFERENCE.md#assumptionbreaker-experiments).

## 5 — AST guidance and diagnostics

- Parse source without importing it. A relative path suggests a trial and
  a syntax error is recorded without aborting the audit.
- Verify that a static hint alone cannot generate a confirmed finding.
  Rules cite observed results and flag inconclusive comparisons.
- [Verification](PROGRESS.md) passed all 62 tests. The [rule list](../REFERENCE.md#ast-guidance-and-diagnostics)
  covers literal path suggestions, parse errors, stage outcomes and comparisons.
  Runtime findings keep possible explanations separate from observations.

## 6 — JSON and HTML reports

- Both formats show matching outcomes, evidence references and hypotheses.
  Test skipped steps, timeouts, sensitive value redaction and HTML escaping.
- Document the JSON schema and demonstrate both reports on a trusted sample.
- [Verification](PROGRESS.md) passed all 69 tests. The [report example and
  schema](../REFERENCE.md#offline-reports) cover offline generation from existing
  records, optional output previews and redaction limitations.

## 7 — Empirical pilot

- Define sampling, isolation review, runtime versions, repeat policy and
  outcome categories before data collection. Use appropriately isolated targets.
- Reproduce counts from saved records and publish denominators, exclusions,
  inconclusive results and limitations alongside the procedure.
- [Protocol](PILOT_PROTOCOL.md) and [research report](PILOT_REPORT.md)
  document six controlled experiments, 21 eligible pairs and three excluded
  version pairs. [Offline regeneration](../REFERENCE.md#controlled-pilot)
  reproduced the published aggregate exactly.

## 8 — Reliability hardening

- Drain both output streams with configurable byte limits. Preserve the retained
  prefixes and truncation flags. Kill the Linux process group on timeout and
  verify cleanup of a descendant holding the output pipes.
- Check Docker isolation before startup, validate stage results, probe interpreter
  versions and reconcile an uncertain container creation with bounded retries.
- Prevent incomplete comparisons and contradictory success claims. Preserve
  observed timeout findings across JSON and HTML and test overlapping redactions.
- Track AST aliases by scope. Return 125 for pilot infrastructure failures.
- Validate protocol identity, trial ordering and baseline groups. Regenerate
  the original published statistics byte for byte from both historical sources.
  See [verification](PROGRESS.md) and [usage](../README.md).

## 9 — Real-world Python project evaluation

- **Implemented.** Use [reviewed configurations](PROJECTS.md) to select
  bounded multi-file snapshots, install and run offline in isolated containers,
  verify transferred hashes and preserve the original fixture interface.
- **Verified with a demonstration.** Compare matching baselines and applicable
  independent variations, distinguish predictions from observations and
  provide JSON and standalone HTML. Preserve the historical pilot results.
- **Evaluated.** Applied the [independent protocol](PROJECT_EVALUATION.md)
  to three verified upstream source snapshots. The [study](INDEPENDENT_EVALUATION.md)
  reports nine paired comparisons, provenance, timing and limitations
  separately from the demonstration and historical synthetic pilot.

Unreviewed targets, arbitrary repository downloads and general remote execution
remain outside scope.

## 10 — Release preparation

- Build a 0.1.0 source distribution and wheel. Verify both CLI entry
  points, the fixtures, demonstration files and pinned protocol outside
  the checkout with a standard-library-only runtime.
- Separate ordinary tests, package verification and real Docker checks in
  [CI](../.github/workflows/ci.yml). Remote results remain unverified.
- Provide a [quick start](../README.md#evaluator-quick-start), sanitized
  [report pair](../README.md#offline-reports), [reference](../REFERENCE.md),
  [contribution guide](../CONTRIBUTING.md), [security policy](../SECURITY.md)
  and [changelog](../CHANGELOG.md). Preserve published research evidence.
- Include the [MIT License](../LICENSE) in source and wheel distributions.
- Before public release, review privacy and reporting
  settings, and verify hosted checks. No publication is part of this milestone.
