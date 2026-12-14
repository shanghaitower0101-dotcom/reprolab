# ReproLab vision

## Problem and research questions

An installation guide can omit a package already present on the author's
machine. A script can rely on the shell's current directory or an undeclared
variable. A failure report often lacks the exact inputs needed to repeat it.
ReproLab aims to answer two questions.

1. Can a specified revision be installed and its selected command run
   successfully in a defined clean Linux environment?
2. Which controlled changes affect that outcome, and how can someone else
   repeat the observation?

Reproducibility here means repeating an installation and execution procedure.
Byte-identical builds and validation of scientific results are outside scope.

## Proposed audit

1. Record the revision, runtime, starting environment, install procedure,
   command, inputs, timeout and success criteria. For a library the command
   might simply import a selected module.
2. The Reproducibility Engine will capture installation and execution as
   separate steps in a fresh environment. If installation fails, record the
   dependent execution step as skipped.
3. Python's abstract syntax tree (AST) represents the structure of source code.
   Inspecting it without importing the project can suggest experiments, such
   as a working-directory change after spotting a relative file path.
4. After a successful baseline, AssumptionBreaker will restore the starting
   state for each trial and vary one condition. Planned variations include
   working directories, paths, permissions, variables and Python versions.
5. Diagnostic rules will cite the changed condition, commands, output, exit
   codes, duration and any timeout or launch errors. Mark inconsistent trials
   as inconclusive and label possible causes as hypotheses.

## Hypothetical example

Suppose a script succeeds from its repository root. Launching the same script
by absolute path from another directory produces a missing-file error for
`settings.json`. If repeated trials confirm this difference, the report can
say the command's outcome depended on the working directory. A relative
lookup is a possible explanation. Whether the behavior violates the project's
documented requirements is a separate question.

## Scope and intended differentiation

Start with a local Linux CLI for Python scripts, command-line applications
and small libraries. Use trusted samples first. Later work adds Docker
isolation and JSON and HTML reports. The initial design needs no external
AI API, hosted service or frontend.

Dependency checks describe declared requirements, static checks identify
source patterns and CI runs a chosen set of jobs. ReproLab aims to connect
these activities by pairing a clean baseline with controlled variations and
preserving the evidence behind each comparison. This is a design goal.
No comparative benchmarks have been run.

## Limitations and study design

- A passing command covers only the inputs and code paths exercised. A zero
  exit code alone cannot establish output correctness.
- Network failures, dependency changes, randomness and timing can affect
  results. A sensitivity may reflect an intentional project requirement.
- Installation can execute code. Review file, credential, network and resource
  isolation before considering untrusted targets. Docker alone cannot
  establish that an audit is safe.
- For a future empirical study, define the sample, pin revisions and runtime
  environments, and publish success criteria. Report installation and
  execution rates separately with denominators, skipped cases and inconclusive
  trials. Limit conclusions to the sampled projects and tested conditions.
