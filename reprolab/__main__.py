"""Command-line entry point for trusted local runs."""

import argparse
import os
import sys
from pathlib import Path

from .records import write_record
from .runner import run_command


def override(value: str) -> tuple[str, str]:
    key, separator, content = value.partition("=")
    if not key or not separator:
        raise argparse.ArgumentTypeError("expected KEY=VALUE with a nonempty key")
    return key, content


def main() -> int:
    parser = argparse.ArgumentParser(prog="python3 -m reprolab")
    commands = parser.add_subparsers(required=True)
    run = commands.add_parser(
        "run", help="run a trusted local program without isolation",
        usage="%(prog)s [options] -- PROGRAM [ARG ...]",
        description="Pass the target command after --. No shell is used.",
        epilog="Commands, overrides and captured output may contain sensitive data.",
        allow_abbrev=False,
    )
    run.add_argument("--cwd", help="working directory for the child only")
    run.add_argument("--env", action="append", type=override, default=[],
                     metavar="KEY=VALUE", help="repeat to override variables, last value wins")
    run.add_argument("--timeout", type=float, default=30.0, help="seconds (default 30)")
    run.add_argument("--record", type=Path, metavar="FILE", help="create a new JSON record")

    argv = sys.argv[1:]
    boundary = argv.index("--") if "--" in argv else len(argv)
    options = parser.parse_args(argv[:boundary])
    command = argv[boundary + 1:]
    if not command:
        run.error("provide a command after --")
    if options.record and os.path.lexists(options.record):
        run.error("record already exists, choose a new path")

    env = dict(options.env)
    cwd = os.path.realpath(options.cwd if options.cwd is not None else ".")
    try:
        result = run_command(command, timeout=options.timeout, cwd=options.cwd, env=env)
    except ValueError as exc:
        run.error(str(exc))

    print(f"Status: {result.status} | Exit code: {result.exit_code} | "
          f"Duration: {result.duration_seconds:.3f}s")
    if result.error:
        print(result.error, file=sys.stderr)
    for label, data in (("stdout", result.stdout), ("stderr", result.stderr)):
        if data:
            # Escape terminal controls while keeping the original bytes in the record.
            print(f"{label}: {data.decode('utf-8', errors='backslashreplace')!r}")

    if options.record:
        try:
            write_record(options.record, result, cwd=cwd, env=env, timeout=options.timeout)
        except OSError as exc:
            print(f"Cannot save record: {exc}", file=sys.stderr)
            return 2
        print(f"Record: {options.record}")

    if result.status == "timeout":
        return 124
    if result.status == "launch_error":
        return 125
    return 0 if result.exit_code == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
