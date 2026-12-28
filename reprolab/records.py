"""Version 1 JSON baseline records for local runs."""

import base64
import json
import os
import platform
import sys
from pathlib import Path

from .runner import ExecutionResult


def host_metadata() -> dict:
    return {
        "python_executable": sys.executable,
        "python_version": platform.python_version(),
        "python_implementation": platform.python_implementation(),
        "system": platform.system(),
        "release": platform.release(),
        "machine": platform.machine(),
    }


def result_fields(result: ExecutionResult) -> dict:
    return {
        "status": result.status,
        "exit_code": result.exit_code,
        "duration_seconds": result.duration_seconds,
        "error": result.error,
        "stdout_base64": base64.b64encode(result.stdout).decode("ascii"),
        "stderr_base64": base64.b64encode(result.stderr).decode("ascii"),
    }


def write_record(
    path: Path, result: ExecutionResult, *, cwd: str, env: dict[str, str], timeout: float
) -> None:
    write_json(path, {
        "schema_version": 1,
        "command": result.command,
        "cwd": cwd,
        "env_overrides": env,
        "timeout_seconds": timeout,
        "host": host_metadata(),
        "target_runtime": None,
        **result_fields(result),
    })


def write_text(path: Path, text: str) -> None:
    """Create a private record without replacing an existing file."""
    with open(path, "x", encoding="utf-8",
              opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        stream.write(text)


def write_json(path: Path, record: dict) -> None:
    write_text(path, json.dumps(record, indent=2, allow_nan=False) + "\n")
