# Independent screening plan 01

**Proposed only.** No upstream program, installer or experiment has run.
Follow [protocol 1](../docs/PROJECT_EVALUATION.md) and the
[transfer contract](../docs/PROJECTS.md) using ReproLab base `0d047c3`.
This is a purposive screening set of distinct upstream CLI implementations
with standard-library execution paths on Linux CPython 3.12. No local
snapshot has been granted trust. No results from the synthetic pilot enter
the predictions or denominators.

## Inclusion log and predictions

Use the three candidates in alphabetical order. Freeze these configurations,
inputs and predictions before collection. Every baseline should exit 0
with empty stderr. Check the following independent oracles manually.
Exact byte equality is required for an unchanged trial, including stderr.

### 1. [Pyflakes 3.2.0](https://github.com/PyCQA/pyflakes/tree/3.2.0)

[MIT](https://github.com/PyCQA/pyflakes/blob/3.2.0/LICENSE).
[Setup](https://github.com/PyCQA/pyflakes/blob/3.2.0/setup.py) declares
Python ≥3.8, uses setuptools or distutils, reads the README and evaluates
a version expression. Exclude setup, test discovery and packaging. The
[proposal](pyflakes.json) calls the console entry in `pyflakes/api.py`
with an absolute source path. The probe is parsed as data, never run.
The [checker](https://github.com/PyCQA/pyflakes/blob/3.2.0/pyflakes/checker.py)
adds comma-separated names from PYFLAKES_BUILTINS to its known names.
This tests a real application setting with a predictable nonzero exit.

- Baseline recognizes review_marker and emits no stdout.
- Removing the setting or replacing it with other_marker should report
  undefined name review_marker at line 1, column 7 and exit 1. These are
  expected lint findings. Check the actual diagnostic, not just the exit.
- Cwd and hash seed should preserve the absolute file lookup and empty output.
  Exclude recursive scans and doctests. A single probe says little about
  the checker’s treatment of other syntax.

### 2. [pyjson5 v0.9.25](https://github.com/dpranke/pyjson5/tree/v0.9.25)

[Apache-2.0](https://github.com/dpranke/pyjson5/blob/v0.9.25/LICENSE)
for selected sources. Exclude separately licensed benchmark data.
[Build metadata](https://github.com/dpranke/pyjson5/blob/v0.9.25/pyproject.toml)
requires Python ≥3.8 and setuptools ≥61 for builds, with a dynamic version.
The [proposal](pyjson5.json) uses the [CLI entry](https://github.com/dpranke/pyjson5/blob/v0.9.25/json5/tool.py)
directly. Its file branch uses Host.read_text_file, lib.loads and lib.dumps.
No temp directory deletion or output-file helper is needed. Limit the parser
to the small fixed input. Exclude stress cases and package builds.

- Expect JSON equivalent to `{"z": 2, "a": "sky"}` in that order with
  double-quoted keys, four-space indentation, no trailing comma and final LF.
- Cwd, path and hash seed should leave bytes unchanged. The adapter supplies
  INPUT_FILE as a CLI argument. This tests file handling, not native variable
  support. The alternate path changes directory, whitespace and Unicode together.

### 3. [python-qrcode v8.2](https://github.com/lincolnloop/python-qrcode/tree/v8.2)

[BSD-3-Clause with retained MIT attribution](https://github.com/lincolnloop/python-qrcode/blob/v8.2/LICENSE).
[Build metadata](https://github.com/lincolnloop/python-qrcode/blob/v8.2/pyproject.toml)
uses Poetry Core, Python ≥3.9 and <4, Windows-only colorama and optional
image packages. The [CLI](https://github.com/lincolnloop/python-qrcode/blob/v8.2/qrcode/console_scripts.py)
looks up distribution metadata before parsing options. The [proposal](python-qrcode.json)
checks the pinned name/version in TOML and writes minimal temporary METADATA
for that lookup. This is a study adapter, not an installed distribution.
Exclude release hooks, factory arguments, image files and optional renderers.
The CLI probes factory imports for help, so retain the exact allowlist and
verify that missing optional packages are tolerated.

- Expect HELLO encoded in a version 1 QR symbol at default M correction.
  Check 15 newline-terminated rows of 29 characters, counting nonbreaking
  spaces and half-block glyphs as characters. Verify the reconstructed
  symbol decodes to HELLO independently before accepting the oracle.
- Changing the hash seed should leave the matrix unchanged. Moving cwd should
  prevent module discovery and exit 1 with a missing qrcode module. This is
  a deliberate source-layout control. Do not attribute it to an installed CLI.
  If a preinstalled copy is found, exclude the run as contaminated.

### Screened out

[docopt 0.6.2](https://github.com/docopt/docopt/tree/0.6.2) has a small
example CLI and MIT terms. Its setup imports the module and the parser
contains ordinary `token =` assignments that trigger the current sensitive
content filter. Keep that protection and exclude this candidate without
editing upstream code.

## Before any future execution

1. Stage each JSON beside its matching root directory in a private Ubuntu
   workspace outside the repository. Obtain only reviewed files from the
   listed release tags, preserving relative paths. Keep licenses and build
   metadata for review separately. The [hash manifest](review-hashes.json)
   covers upstream bytes including review-only files. Verify every digest,
   resolve tags to commits and retain provenance, reviewer, date and acquisition
   method. A digest comparison does not authenticate a maintainer.
2. Copy [probe.txt](inputs/probe.txt) into the pyflakes root and
   [sample.txt](inputs/sample.txt) into the pyjson5 root. These are study
   inputs. Preserve bytes. Recheck the exact snapshot, adapter and container
   image before granting trust. No third-party source is bundled here.
3. Audit first. Pyflakes and pyjson5 use an isolated interpreter version
   check as setup. Their adapters explicitly insert the snapshot root.
   No candidate measures package installation or dependency resolution.
   Check the oracle, controls, transfer, identity and removal before scoring.
4. Use two experiment passes per eligible candidate in declared order and
   reverse order via repeated `--only`. Hold all other inputs fixed.
   Nine planned project-factor pairs comprise six unchanged predictions
   and three expected failures. Count only complete concordant pairs once.
   Keep launch, setup, infrastructure and cleanup failures distinct from
   predicted application exits. Skip unrelated permissions/timezone trials
   and cross-version comparisons without a verified second interpreter.
5. Retain per-project records privately, with exclusions and reasons, then
   report predicted versus observed categories and discrepancies separately.
   Check manual oracle failures even when comparisons match. Document any
   protocol amendments before reruns. Do not infer ecosystem rates or a
   portability defect from these adapter-specific effects.
