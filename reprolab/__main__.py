"""Command-line entry point for trusted local runs."""

import argparse
import json
import os
import signal
import sys
from pathlib import Path

from . import __version__
from .audit import RESOURCES, audit
from .experiments import VARIATIONS, experiment
from .guidance import analyze
from .html_report import render
from .pilot import pilot_cli
from .docker import DockerError
from .records import write_json, write_record, write_text
from .reports import build_report
from .runner import DEFAULT_LIMIT, run_command


def override(value: str) -> tuple[str, str]:
    key, separator, content = value.partition("=")
    if not key or not separator:
        raise argparse.ArgumentTypeError("expected KEY=VALUE with a nonempty key")
    return key, content


def docker_cli(options: argparse.Namespace) -> int:
    path = options.record
    if os.path.lexists(path):
        print("Record already exists, choose a new path", file=sys.stderr)
        return 2
    previous = signal.signal(signal.SIGTERM, signal.default_int_handler)
    try:
        if options.action == "experiment":
            record = experiment(options.config, options.only, trusted_project=options.trusted_project)
        else:
            record = audit(options.config, trusted_project=options.trusted_project)
        write_json(path, record)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"Configuration or record error: {exc}", file=sys.stderr)
        return 2
    finally:
        signal.signal(signal.SIGTERM, previous)
    analysis = record["analysis"]
    if "project" in record:
        project = record["project"]
        print(f"Project: {project['name']} | Source SHA-256: {project['source_sha256']}")
    if analysis["status"] == "parse_error":
        print(f"AST002: {analysis['error']['message']}")
    elif analysis["hints"]:
        print("AST001: relative path candidates, suggested trial: cwd")
    for finding in record["diagnostics"]:
        print(f"{finding['rule_id']} [{finding['status']}] {finding['observation']}")
    if options.action == "experiment":
        print(f"Baseline: {record['baseline']['outcome']}")
        if record["baseline_check"]:
            print(f"Baseline repeat: {record['baseline_check']['finding']}")
        for item in record["trials"]:
            detail = item.get("reason") or ", ".join(item["changed_fields"])
            if item.get("expected"):
                detail += f" (expected {item['expected']}, {item['assessment']})"
            print(f"{item['id']:<16} {item['finding']:<24} {detail}".rstrip())
        print(f"Experiment: {record['outcome']} | Record: {path}")
        return {"completed": 0, "infrastructure_error": 125, "cleanup_failed": 125,
                "interrupted": 130}.get(record["outcome"], 1)
    print(f"Audit: {record['outcome']} | Container: {record['container_name']}")
    for step in ("install", "execute"):
        data = record[step]
        print(f"{step}: {data['status']} | exit: {data.get('exit_code')}")
    print(f"Cleanup: {record['cleanup']['status']} | Record: {path}")
    if record["error"]:
        print(record["error"], file=sys.stderr)
    return {"success": 0, "install_timeout": 124, "execute_timeout": 124,
            "infrastructure_error": 125, "cleanup_failed": 125,
            "interrupted": 130}.get(record["outcome"], 1)


def report_cli(options: argparse.Namespace) -> int:
    try:
        paths = [p for p in (options.json, options.html) if p is not None]
        if not paths or len({p.resolve() for p in paths}) != len(paths):
            raise ValueError("choose --json and/or --html with distinct output paths")
        for path in paths:
            if os.path.lexists(path) or not path.parent.is_dir():
                raise ValueError(f"expected a new file in an existing directory: {path}")
        report = build_report(options.source, options.preview)
        if options.json:
            write_json(options.json, report)
        if options.html:
            write_text(options.html, render(report))
    except (OSError, ValueError, RecursionError, RuntimeError) as exc:
        print(f"Report error: {exc}", file=sys.stderr)
        return 2
    print("Created " + ", ".join(map(str, paths)))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="python3 -m reprolab" if __name__ == "__main__" else "reprolab",
        description="Audit trusted Python programs and compare controlled Linux runs.",
    )
    parser.add_argument("--version", action="version", version=f"reprolab {__version__}")
    commands = parser.add_subparsers(required=True, dest="action")
    commands.add_parser("resources", help="print the directory containing bundled fixtures and examples")
    pilot = commands.add_parser("pilot", help="collect or summarize the controlled pilot")
    operations = pilot.add_subparsers(required=True, dest="operation")
    collect = operations.add_parser("collect", help="run trusted Docker trials")
    collect.add_argument("directory", type=Path, help="new private evidence directory")
    summary = operations.add_parser("summarize", help="aggregate saved evidence offline")
    summary.add_argument("source", type=Path, help="raw directory or compact observations JSON")
    summary.add_argument("--output", type=Path, required=True, help="new statistics JSON")
    summary.add_argument("--observations", type=Path, help="export compact observations from raw data")
    report = commands.add_parser("report", help="summarize a saved record offline")
    report.add_argument("source", type=Path, help="version 1 baseline, audit or experiment")
    report.add_argument("--json", type=Path, metavar="FILE", help="new JSON report")
    report.add_argument("--html", type=Path, metavar="FILE", help="new offline HTML report")
    report.add_argument("--preview", action="store_true",
                        help="include limited output previews, which may contain sensitive text")
    static = commands.add_parser("analyze", help="inspect Python syntax without running it")
    static.add_argument("source", type=Path, help="trusted UTF-8 Python file")
    check = commands.add_parser("audit", help="audit a trusted fixture or reviewed project in Docker",
                                allow_abbrev=False)
    check.add_argument("config", type=Path, help="trusted JSON audit configuration")
    check.add_argument("--record", required=True, type=Path, help="new JSON audit file")
    trials = commands.add_parser("experiment", help="compare trusted Docker runs",
                                 allow_abbrev=False)
    trials.add_argument("config", type=Path, help="trusted JSON audit configuration")
    trials.add_argument("--record", required=True, type=Path, help="new JSON experiment file")
    for subcommand in (check, trials):
        subcommand.add_argument("--trusted-project", action="store_true",
                                help="confirm you reviewed and trust the local project and commands")
    trials.add_argument("--only", choices=VARIATIONS, action="append",
                        help="select one variation, repeat to combine selections (default all)")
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
    run.add_argument("--max-output-bytes", type=int, default=DEFAULT_LIMIT,
                     help="retained bytes per stream, 0 to 16777216 (default 1048576)")
    run.add_argument("--record", type=Path, metavar="FILE", help="create a new JSON record")

    argv = sys.argv[1:]
    boundary = argv.index("--") if "--" in argv else len(argv)
    options = parser.parse_args(argv[:boundary])
    if options.action == "resources":
        if boundary != len(argv):
            parser.error("resources takes no arguments")
        print(RESOURCES)
        return 0
    if options.action == "pilot":
        if boundary != len(argv):
            pilot.error("unexpected arguments after --")
        try:
            return pilot_cli(options)
        except (KeyError, TypeError, AttributeError, OverflowError):
            print("Pilot error: malformed or incomplete evidence", file=sys.stderr)
            return 2
        except KeyboardInterrupt:
            return 130
        except DockerError as exc:
            print(f"Pilot infrastructure error: {exc}", file=sys.stderr)
            return 125
        except (OSError, ValueError, RecursionError) as exc:
            print(f"Pilot error: {exc}", file=sys.stderr)
            return 2
    if options.action == "report":
        if boundary != len(argv):
            report.error("unexpected arguments after --")
        return report_cli(options)
    if options.action == "analyze":
        if boundary != len(argv):
            static.error("unexpected arguments after --")
        try:
            source = options.source.read_text(encoding="utf-8")
        except (OSError, ValueError) as exc:
            static.error(str(exc))
        result = analyze(source, str(options.source))
        print(json.dumps(result, indent=2))
        return int(result["status"] == "parse_error")
    if options.action in ("audit", "experiment"):
        if boundary != len(argv):
            parser.error("specify commands in the audit configuration")
        return docker_cli(options)
    command = argv[boundary + 1:]
    if not command:
        run.error("provide a command after --")
    if options.record and os.path.lexists(options.record):
        run.error("record already exists, choose a new path")

    env = dict(options.env)
    cwd = os.path.realpath(options.cwd if options.cwd is not None else ".")
    try:
        result = run_command(command, timeout=options.timeout, cwd=options.cwd, env=env,
                             max_output_bytes=options.max_output_bytes)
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
        if getattr(result, label + "_truncated"):
            print(f"{label} truncated at {result.max_output_bytes} bytes", file=sys.stderr)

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
