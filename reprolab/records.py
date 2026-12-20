"""Version 1 JSON baseline records for local runs."""

import base64
import json
import os
import platform
import sys
from pathlib import Path

from .runner import ExecutionResult


def write_record(
    path: Path, result: ExecutionResult, *, cwd: str, env: dict[str, str], timeout: float
) -> None:
    """Create a private record without replacing an existing file."""
    record = {
        "schema_version": 1,
        "command": result.command,
        "cwd": cwd,
        "env_overrides": env,
        "timeout_seconds": timeout,
        "host": {
            "python_executable": sys.executable,
            "python_version": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
        },
        "target_runtime": None,
        "status": result.status,
        "exit_code": result.exit_code,
        "duration_seconds": result.duration_seconds,
        "error": result.error,
        "stdout_base64": base64.b64encode(result.stdout).decode("ascii"),
        "stderr_base64": base64.b64encode(result.stderr).decode("ascii"),
    }
    with open(path, "x", encoding="utf-8",
              opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
        stream.write("\n")
