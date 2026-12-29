# Security policy

ReproLab 0.1.0 is under development. Use the current reviewed source with
trusted local inputs only. There is no supported service for executing
arbitrary repositories.

## Report a concern privately

Use the repository's **Security → Report a vulnerability** option if enabled.
If no private channel is available, request one from the maintainer without
posting sensitive details. Never include raw records, credentials or working
exploit material in a public issue. Include the version, affected command,
expected boundary, observed behavior and a minimal sanitized reproduction
in your private report.

## Execution boundaries

- `run` starts a host process with the inherited environment. A timeout
  signals its Linux process group. Detached descendants can survive.
- `analyze` parses source without importing it. Use small trusted inputs.
  Parsing and report generation can consume memory and CPU.
- Review all target files, configuration, interpreter arguments, installer
  steps and image identity. `--trusted-project` records a decision by the
  operator. File filters and source hashes cannot prove trust.
- Docker operations require a trusted daemon and local image. The backend
  checks effective isolation and uses no host mounts. Containers share the
  kernel and can modify temporary state between setup and execution.
  See [controls and cleanup](REFERENCE.md#isolation-and-cleanup).
- If interrupted, check `docker ps -a --filter label=reprolab.audit`.
  Match any remaining container to your audit before taking action.

## Evidence handling

Use a private directory such as `mktemp -d`. Raw records can contain paths,
commands, overrides, reversible Base64 output, error text and host metadata.
Keep them outside Git. The [report command](REFERENCE.md#offline-reports)
omits stream previews by default. Free text, file names, hashes and optional
previews can still expose information. Review every output manually before
sharing. A matching digest identifies bytes and cannot authenticate their origin.
