# Contributing to ReproLab

Start with the [roadmap](docs/ROADMAP.md), [progress](docs/PROGRESS.md) and
[security policy](SECURITY.md). The project is preparing its first release.
ReproLab uses the [MIT License](LICENSE). Discuss substantial changes before contributing.

## Development

Use Linux and Python 3.12 from the project root. Windows contributors using
Codex should follow the [Ubuntu WSL wrapper](AGENTS.md). The application
and tests use the Python standard library. You can run them directly
from the checkout.

```bash
python3 -m reprolab --help
python3 -m unittest discover -s tests -v
git diff --check
```

For trusted Docker tests, check the Linux daemon and approved local image
first. Review any changed code, fixture, test and build configuration
before running it. Avoid running external pull requests on a privileged host.

```bash
docker version
docker image inspect python:3.12-slim --format '{{.Id}} {{json .RepoDigests}}'
REPROLAB_DOCKER_TESTS=1 python3 -m unittest discover -s tests -v
docker ps -aq --filter label=reprolab.audit
```

The last command lists any remaining audit containers, including concurrent
sessions. Investigate unexpected IDs before removing anything.

## Build and verify

Use a Python installation with pip and venv support. On systems without
ensurepip, use a pre-provisioned virtual environment with pip. Hatchling
is the build backend. The `build` frontend and backend are build-time tools.
From the checkout, the following Bash commands use two temporary environments.

```bash
work=$(mktemp -d)
root=$PWD
python3 -m venv "$work/build"
"$work/build/bin/python" -m pip install build
"$work/build/bin/python" -m build --outdir "$work/dist"
python3 -m venv "$work/check"
source "$work/check/bin/activate"
python -m pip install --no-index --no-deps "$work"/dist/*.whl
(
  cd "$work" || exit 1
  python -m pip check
  reprolab --version
  python -m reprolab --version
  python "$root/tests/test_distribution.py"
)
deactivate
```

Build the wheel from the source distribution and check the installed
resources from outside the checkout. Keep package inputs explicit in
[pyproject.toml](pyproject.toml). Exclude raw records, research snapshots
and generated reports. The version comes from [the package](reprolab/__init__.py).

## Review checklist

- Include a focused regression test, the observable behavior and exact
  verification results. Identify skipped tests and infrastructure failures.
- Preserve CLI compatibility, record versions and the distinction between
  observations, hypotheses and suggestions. Keep runtime dependencies minimal.
- Document new behavior. Keep original protocols, predictions and measured
  study artifacts intact. Use fresh private paths for new evidence.
- Never submit credentials, private execution records or upstream snapshots.
  Inspect the entire diff, including generated examples.
- For reporting changes, check escaped text, offline operation and the paired
  [HTML](examples/reports/ledger.html) and [JSON](examples/reports/ledger.json)
  sample. Regenerate both from one reviewed demonstration if needed.

## Continuous integration

[GitHub Actions](.github/workflows/ci.yml) defines ordinary test jobs on
Python 3.12, 3.13 and 3.14 and a Python 3.12 distribution check for pushes
and pull requests. The separate integration job runs on pushes and
same-repository pull requests. It explicitly pulls the approved image tag
and logs its identity. The tag can move. Historical pilot collection
requires the [original image identity](docs/PILOT_REPORT.md#experimental-setup).

Use hosted runners with read-only repository access, no persisted checkout
credentials and no secrets. Do not switch to privileged pull request triggers.
Review pinned action revisions before updating them.
