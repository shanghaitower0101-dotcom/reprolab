# Reviewed local Python projects

ReproLab can evaluate a small, manually reviewed local snapshot. Use Ubuntu
WSL, the project root, Python 3.12, Docker Desktop and the existing local
`python:3.12-slim` image. No downloads or host installations are needed.
The review flag is a human trust decision. ReproLab cannot establish the
authorship or safety of code from its configuration or fingerprints.

## Try the demonstration

Use a fresh directory for the records. These commands run the bundled demo
through the same audit, experiment and offline report engines as the fixtures.

```bash
out=$(mktemp -d)
python3 -m reprolab audit examples/minimal.json --trusted-project --record "$out/minimal.json"
python3 -m reprolab audit examples/ledger.json --trusted-project --record "$out/audit.json"
python3 -m reprolab experiment examples/ledger.json --trusted-project --record "$out/experiment.json"
python3 -m reprolab report "$out/experiment.json" --json "$out/report.json" --html "$out/report.html"
python3 -m reprolab experiment examples/ledger.json --only env --trusted-project --record "$out/env.json"
```

Open the standalone HTML at `$out/report.html`. The [minimal configuration](../examples/minimal.json)
uses a version check for a dependency-free script and a command that imports
a local module and reads a second file. The [full example](../examples/ledger.json)
copies a two-module CLI into disposable storage during setup. It reads the
provided input and writes a report. The verified baseline stdout was

```text
Reading list · 00:00
apple 1
lime 1
pear 2
```

The full experiment produced two matching baselines, four unchanged comparisons
(cwd, unset, path and hash seed), two intentional output changes (style and
timezone), one expected write failure (permissions) and one skipped version
trial. All seven evaluated predictions matched. These are ReproLab examples
written for this milestone. They supply no independent validation.

## Add a project

1. Review the exact local files, setup code, command arguments, expected
   behavior and provenance. Keep a dedicated, stable review directory on
   the Ubuntu filesystem. Do not run the target through the host `run` command.
2. Copy the minimal or full JSON configuration beside that directory. Set
   `project.root` to its name and list each needed file explicitly. Do not
   include the configuration, private data, logs or generated records.
3. Edit both commands for the container filesystem. Choose only relevant
   variations and declare predictions before measurement. Follow the
   [independent evaluation protocol](PROJECT_EVALUATION.md) for research.
4. Run the example commands with your configuration path and new output
   paths. Inspect installation, execution, streams, fingerprints and cleanup
   before interpreting any differences. Omit the experiment command if no
   factors apply. Re-review every source or configuration change.

### Configuration

Use a regular UTF-8 JSON file up to 256 KiB with an object at the top level.
Duplicate keys, symlinked configurations and unknown options are errors.
Use `project` in place of `fixture`. The project form requires
`--trusted-project` on each audit or experiment.

| Field | Contract |
| --- | --- |
| `image` | Exactly `python:3.12-slim`, resolved locally and pinned within an experiment |
| `project` | Object with printable `name`, `provenance`, optional `version`, `root` and `files`. Give a checkable origin and revision. |
| `project.root` | Directory relative to the configuration's parent, or `.` |
| `project.files` | Unique relative POSIX file names under that root, including at least one Python file |
| `install`, `execute` | Nonempty argument arrays starting with `python` or `python3`. No shell expansion. Up to 128 arguments and 32 KiB serialized per command. |
| `install_timeout`, `execute_timeout` | Separate positive seconds up to 300 |
| `cwd` | Optional execution directory relative to the snapshot, default `.`. A subdirectory must contain a listed file. Installation always starts at `/tmp/project`. |
| `env` | Optional execution-only map of up to 32 uppercase application names to nonempty printable strings. Maximum 32 KiB serialized. No credentials or runtime, loader, proxy and package-manager control variables. |
| `max_output_bytes` | Optional 0–1048576 per stream per stage, default 1048576 |
| `resources` | Optional integer ceilings, `cpu_percent` 25–100, `pids` 16–64 and `memory_mib` 128–256. Defaults are the upper limits with no extra swap. |
| `experiments` | Optional object mapping trial IDs below to options. An empty object permits audits only. |

The execution baseline uses UTC, hash seed 1, the selected working directory
and a private writable `/tmp/output`. Prefer an absolute entry-point path so
a changed cwd still reaches the same script. Only setup and execution in
the same audit share files. A new audit starts with the original snapshot.

### Trial options

Each value is an object. Add optional `expected` with one of `unchanged`,
`execution_failure`, `timeout` or `changed_output`. The prediction is compared
after measurement. Assessments are `as_expected`, `review_needed`,
`unspecified` or `not_evaluated`. A mismatch calls for review against the
application contract. No outcome alone proves a defect.

| ID | Required options and single execution change |
| --- | --- |
| `cwd` | No options. Start in empty `/tmp/other`. |
| `unset` | `key` names an explicit application override to remove. |
| `env` | `key` and a different `value` replace one override. |
| `timezone` | No options. Change `TZ` from UTC0 to JST-9. |
| `path` | `key` points at a listed file via an absolute `/tmp/project/…` path. Prepare a byte copy at `/tmp/sample café.txt` after setup in every run, and select it only for this trial. |
| `permissions` | `key` must point at `/tmp/output`. Change its mode from 0700 to 0500. |
| `hash-seed` | No options. Change `PYTHONHASHSEED` from 1 to 2. |
| `python-version` | No options. Select a verified alternate minor if available, otherwise record a skip. |

Omitting `--only` runs the declared trials in JSON order. Repeat `--only`
to select a subset in a specific order. An undeclared ID is an error.
Two matching successful baselines are required. Every trial repeats installation
in a new container. A completed experiment can include failures or skips.
Use the existing [CLI exit codes](../REFERENCE.md#comparing-evidence).
The AST scanner reads allowlisted Python files without importing them. It
cannot prove which code paths execute.

### Transfer, evidence and limits

- Up to 64 regular, single-link UTF-8 files, 512 KiB each and 2 MiB total.
  Supported suffixes are `.py`, `.txt`, `.csv`, `.json`, `.toml` and `.md`.
  No automatic traversal. Absolute paths, dot segments, hidden entries,
  links, special files, common environment/cache directories, suspicious
  names and some credential-like content are rejected. This filter can
  miss secrets or reject benign content. Review the allowlist yourself.
- One snapshot is read before Docker starts. A private temporary file feeds
  an isolated Python loader through Docker stdin. It verifies each file's
  content hash in the container before installation. No host mount, archive
  extraction or Docker socket is used. Ownership, timestamps, file modes
  and empty directories are not transferred. Avoid concurrent edits.
- The snapshot lives in the existing bounded, noexec tmpfs. The approved
  image supplies the interpreter and standard library. Support covers
  offline preparation and pure Python sources. Remote installs, host virtual
  environments, binary wheels, native builds and services are outside scope.
  The [Docker restrictions](../REFERENCE.md#isolation-and-cleanup) still apply.
- Audit records contain the declared project identity, a per-file SHA-256
  manifest, total bytes, transfer verification, command arrays and stage
  contexts. Source and configuration fingerprints hash the sorted-key
  Python JSON serialization of the manifest and parsed configuration.
  The experiment also records selected order and per-trial expectations.
  Keep the original reviewed inputs separately. A hash cannot verify origin.
- Commands, variables, file names, provenance, hashes and streams can contain
  sensitive information. Keep raw records private. Reports include project
  identity, fingerprints, limitations and trial assessments. Inspect them
  before sharing. Docker shares a kernel and cannot make untrusted code safe.
