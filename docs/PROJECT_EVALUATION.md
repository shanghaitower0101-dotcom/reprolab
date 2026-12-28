# Independent project evaluation · protocol 1

## Selection before execution

Aim for three to five independently maintained Python CLI projects from
different source trees. Inventory the available local candidates first and
retain an inclusion log, including rejected candidates and reasons. Select
in alphabetical order among eligible candidates. Each needs an identifiable
author or upstream, an independently checkable release or commit, review
of the exact source snapshot, installation instructions and command by a
trusted reviewer, and permission to use the input. Record the reviewer, date,
upstream reference and retrieval method privately. A provenance string alone
does not establish trust.

Require a small multi-file program, a deterministic noninteractive task with
a checkable result, Linux and Python 3.12 compatibility, and offline setup
within the documented transfer and resource limits. Exclude unknown origins,
unreviewed build steps, secrets, network requirements and generated ReproLab
examples. Do not select or drop a project based on the detector's results.

## Method

1. Prepare a separate local configuration per snapshot using the
   [project guide](PROJECTS.md). Before measuring, record the expected baseline
   output or a manual oracle, applicable variations and predicted categories
   with reasons from the project's own documentation. Exclude irrelevant factors.
2. Record the engine revision, host, date and Docker image ID and digest.
   Run an audit and inspect both stages against the oracle. Keep failures.
   Run two full experiments, reversing the selected factor order with repeated
   `--only` options on pass two. Use fresh record paths. Hold source, configuration,
   deadlines, controls and image fixed. Stop on infrastructure or cleanup errors.
3. Inspect both repeated baselines and each independent trial. Match the
   fingerprints, image and effective controls across passes. Compare statuses,
   exit codes and both complete streams, ignoring timings and container IDs.
   A baseline must also meet the manual oracle. Flag drift, missing or truncated
   evidence, failed setup and discordant repeats as inconclusive for comparisons.
   Record skipped factors separately. Keep all denominators and raw records private
   until reviewed for sensitive content.
4. For each project report provenance, version, fingerprints, install and
   baseline outcomes, factors attempted, skipped and inconclusive, expected
   and observed changes, record paths and diagnostic evidence references.
   Count one project × factor once across technical repeats. A changed stream
   can be intentional. Establish a defect only after independent reproduction
   and checking the documented contract. Document the reproducer and rationale.

## Validity and status

Local availability, manual selection, small samples, shared image, single-factor
changes and two repeats limit generalization. Exact byte differences include
benign formatting. A path with both spaces and Unicode cannot isolate their
individual effects. Do not pool this study with the synthetic pilot.

**Completed for screening set 01.** The initial local inventory contained
no eligible independent snapshots. Following the [frozen screening plan](../evaluation/README.md),
the three specified upstream releases were acquired by commit and checked
against the existing manifest. The plan records the pre-execution state.
See the [measured results](INDEPENDENT_EVALUATION.md) for the two passes,
manual checks and limitations. The bundled demonstration remains excluded.
