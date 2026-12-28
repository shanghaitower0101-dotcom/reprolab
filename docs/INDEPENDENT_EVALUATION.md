# Independent evaluation 01 · Three Python source trees

On 2026-12-28 UTC, all three initial audits succeeded. **Nine of nine
project–factor comparisons matched their prior predictions in both orders.**
Six showed no change. Three produced expected nonzero exits. No genuine
portability defect was established.

[Screening plan and predictions](../evaluation/README.md) ·
[Protocol](PROJECT_EVALUATION.md) · [Sanitized results](independent-results.json)

## Scope and provenance

This was a purposive sample of independently maintained projects with small
offline tasks. The predictions were frozen locally before acquisition. They
were neither blinded nor publicly registered. The study is separate from the
[synthetic pilot](PILOT_REPORT.md). No generated demonstration counts here.

| Release and immutable upstream tree | License | Files verified | Setup and task |
| --- | --- | ---: | --- |
| [Pyflakes 3.2.0](https://github.com/PyCQA/pyflakes/tree/881ed2f00255cb247577adad59d4f05122a5f87a) | MIT | 8 | Check interpreter, lint a probe with a configured built-in |
| [dpranke/pyjson5 0.9.25](https://github.com/dpranke/pyjson5/tree/43901a8f45579b6d987245edffd8c8fd5cb6a158) | Apache-2.0 for selected files | 10 | Check interpreter, serialize a JSON5 file as JSON |
| [python-qrcode 8.2](https://github.com/lincolnloop/python-qrcode/tree/3704f57a1107dbf553a50f5b531da3859abe19cf) | BSD-3-Clause with MIT attribution | 18 | Assert TOML identity, write temporary lookup metadata, render HELLO in text mode |

GitHub tag references were resolved with `git ls-remote`, using peeled
commits for annotated tags. All 36 files retrieved by commit matched the
[prior SHA-256 manifest](../evaluation/review-hashes.json). Review-only files
such as licenses and Pyflakes setup stayed outside the runtime allowlists.
The two local study inputs were copied unchanged. Static review covered
entry points, imports, selected file operations, adapters and build metadata.
No upstream installer ran. No candidate was excluded after acquisition.
The original docopt screening exclusion stands.

The runner was ReproLab `0d047c34810271ec15c1709fe955d71e12cb5607` on
Ubuntu WSL2 x86-64 with Python 3.12.3 and Docker 29.10.2. The Linux amd64
target used Python 3.12.16. Local `python:3.12-slim` had ID
`sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14`
and repository digest `python@` followed by that ID. All 33 audits used
the same image, verified file transfer and [isolation settings](../README.md#isolation-and-cleanup).
Each had a fresh container, disabled networking, non-root execution, no
host mounts, 10-second limits per stage and 65,536 bytes per stream.

## Evidence and interpretation

Each project had one initial audit and two experiment passes. Each pass
began with two fresh baselines, followed by one trial per selected factor.
Pass two reversed the order. All 33 setup stages exited zero. All 12
experiment baselines and three initial executions exited zero with empty
stderr. Within each project both stages' complete bytes, statuses, codes
and errors matched across the five baseline observations. The comparison
also checked fingerprints, runtime, settings and the single changed factor.
No stream was truncated.

| Project | Factor | Predicted | Forward | Reverse |
| --- | --- | --- | --- | --- |
| Pyflakes | cwd | Unchanged | Unchanged | Unchanged |
| Pyflakes | unset | Exit 1 | Exit 1 | Exit 1 |
| Pyflakes | env | Exit 1 | Exit 1 | Exit 1 |
| Pyflakes | hash-seed | Unchanged | Unchanged | Unchanged |
| pyjson5 | cwd | Unchanged | Unchanged | Unchanged |
| pyjson5 | path | Unchanged | Unchanged | Unchanged |
| pyjson5 | hash-seed | Unchanged | Unchanged | Unchanged |
| python-qrcode | cwd | Exit 1 | Exit 1 | Exit 1 |
| python-qrcode | hash-seed | Unchanged | Unchanged | Unchanged |

All 18 trial executions were compared. Twelve exited zero, six exited one.
There were zero unexpected outcomes, skips, inconclusive pairs, timeouts,
infrastructure errors or cleanup failures. All 33 container IDs were unique
and all removals were verified. Unselected factors are outside the denominator.

- **Pyflakes** produced empty baseline stdout. Removing PYFLAKES_BUILTINS
  or replacing review_marker with other_marker reported an undefined
  review_marker at probe.txt line 1, column 7, on stdout. This is intended
  checker behavior. The probe was input data, never a host program.
- **pyjson5** emitted valid four-space-indented JSON with z equal to 2,
  followed by a equal to sky, double-quoted keys and a final newline.
  All comparisons were byte-identical. The adapter passed the selected
  file name to the CLI. The path trial combined location, spaces and Unicode.
- **python-qrcode** printed 15 rows of 29 characters. An independent check
  reconstructed the 21×21 matrix inside the quiet zone, read its
  [level M format bits](https://www.thonky.com/qr-code-tutorial/format-version-tables),
  removed the [mask](https://www.thonky.com/qr-code-tutorial/mask-patterns)
  and decoded the five alphanumeric characters as HELLO. This narrow check
  did not test error correction. In the empty directory, Python reported
  `ModuleNotFoundError: No module named 'qrcode'` before the application
  started. The source tree depended on cwd for module discovery. This
  control says nothing about the installed distribution.

### Execution overhead

For each variation subtract the installation and execution durations from
the host audit duration, convert to milliseconds and round to three decimals
before aggregation. This residual includes Docker lifecycle, transfer,
interpreter probes, transport and cleanup. It cannot measure slowdown versus
native execution. The sum of all 33 host audit durations was 58.151 seconds.

| Variation audits | Count | Median residual (ms) |
| --- | ---: | ---: |
| Pyflakes | 8 | 1,541.845 |
| pyjson5 | 6 | 1,541.860 |
| python-qrcode | 4 | 1,608.626 |
| Combined | 18 | 1,558.773 |

Combined range was 1,424.607–1,714.764 ms. The JSON lists timings in forward
then reverse order. Technical repeats are not independent projects. Three
selected commands, one environment, minimal inputs and two passes cannot
estimate population reliability. Packaging, dependency installation, other
Python versions and arbitrary repositories were not tested.

## Reproduction

From the Ubuntu ReproLab root use the approved local image above. Create
a private workspace outside Git. For each entry in the original manifest,
use the repository and exact commit linked above to retrieve only its listed
paths from `https://raw.githubusercontent.com/OWNER/REPO/COMMIT/PATH`.
Verify the original SHA-256 before accepting each file. Stop that candidate
on any mismatch. Keep review-only files separate. Stage each unchanged
configuration and its allowlisted source tree and study input as described in
the [screening plan](../evaluation/README.md). Review the exact files and
commands again before using the trust flag.

Use one dedicated Ubuntu Bash session from the ReproLab root. Replace
`$HOME/reprolab-study` with your prepared directory outside Git. It should
contain each eligible project's JSON beside the matching source directory,
for example `pyflakes.json` beside `pyflakes/`. Resolve the existing directory
to an absolute path and create a fresh private record directory. Setup failure
exits this session so an empty variable cannot redirect records elsewhere.

```bash
umask 077
work=$(realpath -e -- "$HOME/reprolab-study") || exit 1
[[ -d "$work" ]] || exit 1
raw=$(mktemp -d /tmp/reprolab-independent.XXXXXXXX) || exit 1
printf 'Private records in %s\n' "$raw"

audit_one() {
  cmp "evaluation/$1.json" "$work/$1.json" || return 2
  python3 -m reprolab audit "$work/$1.json" --trusted-project --record "$raw/$1-audit.json"
}
compare_twice() {
  local name=$1 factor
  local -a factors forward=() reverse=()
  case "$name" in
    pyflakes)      factors=(cwd unset env hash-seed) ;;
    pyjson5)       factors=(cwd path hash-seed) ;;
    python-qrcode) factors=(cwd hash-seed) ;;
    *) return 2 ;;
  esac
  cmp "evaluation/$name.json" "$work/$name.json" || return 2
  for factor in "${factors[@]}"; do
    forward+=(--only "$factor")
    reverse=(--only "$factor" "${reverse[@]}")
  done
  python3 -m reprolab experiment "$work/$name.json" --trusted-project \
    --record "$raw/$name-forward.json" "${forward[@]}" || return $?
  python3 -m reprolab experiment "$work/$name.json" --trusted-project \
    --record "$raw/$name-reverse.json" "${reverse[@]}"
}
```

Run one audit at a time for verified candidates only. Stop on infrastructure
or cleanup errors. Inspect each audit's top-level `install`, `execute` and
`cleanup` against the oracle before accepting it for comparisons.

```bash
audit_one pyflakes
audit_one pyjson5
audit_one python-qrcode
```

Run each eligible comparison individually. The CLI takes one factor per
`--only`. The helper reverses complete option/value pairs and stops if the
forward pass exits nonzero. Exit zero can include skipped or failed trials,
so check both records. The final inventory covers all labeled containers.

```bash
compare_twice pyflakes
compare_twice pyjson5
compare_twice python-qrcode
docker ps -a --filter label=reprolab.audit
```

Keep records private. Use a new `raw` directory for retries because existing
records are refused. Verify `selected` and the ordered trial IDs against the
plan in both directions. Inspect `baseline`, `baseline_repeat` and
`baseline_check`. Compare `trials[].audit.execute` against the
manual oracles and `diagnostics[].evidence` against the referenced fields.
Exclude discordant or incomplete pairs from agreement counts and retain
their reasons. The sanitized summary omits raw streams, commands, host paths
and container IDs. Byte-level verification requires the private evidence
or a fresh run. Timings will vary.
