# Changelog

## 0.1.0 — Unreleased

First development release candidate for Linux. No package or release tag has
been published as part of this preparation.

### Included

- Local command execution with bounded byte capture, process-group timeouts
  and versioned baseline evidence.
- Offline Docker audits for trusted fixtures and reviewed Python snapshots,
  with separate setup, execution, transfer and cleanup evidence.
- AssumptionBreaker comparisons across eight environmental factors, repeated
  baselines, AST guidance and evidence-linked diagnostic rules.
- Offline JSON and HTML reports. The trial table separates predictions from
  observed outcomes and identifies unexpected results requiring review.
- [Synthetic pilot](docs/PILOT_REPORT.md) with offline replay and a separate
  [three-project evaluation](docs/INDEPENDENT_EVALUATION.md).
- Source and wheel packaging, `reprolab` and `python3 -m reprolab` entry
  points, `--version`, `resources`, reviewed demo files and CI configuration.

### Limits

The runtime uses the Python standard library. Docker workflows need an
approved local image. Execution is restricted to trusted inputs.
See [security](SECURITY.md) and [release progress](docs/PROGRESS.md).
