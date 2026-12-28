"""Version 1 JSON baseline records for local runs."""

import base64
import json
import math
import os
import platform
import sys
from pathlib import Path

from .runner import DEFAULT_LIMIT, ExecutionResult


def unique_object(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate JSON field")
    return data


def truncated(stage):
    return any(stage.get(key) for key in ("stdout_truncated", "stderr_truncated"))


def consistent_exit(stage):
    code = stage.get("exit_code")
    if stage.get("status") == "completed":
        return type(code) is int and stage.get("error") is None
    if stage.get("status") == "timeout":
        return code is None and stage.get("error") is None
    return stage.get("status") == "launch_error" and code is None


def stage_outcome(step, stage):
    if not consistent_exit(stage):
        return "inconclusive"
    if stage["status"] == "timeout":
        return step + "_timeout"
    return "success" if stage["exit_code"] == 0 else step + "_failed"


def valid_result(stage, *, complete=True):
    """Check a target result, allowing the original v1 layout without capture fields."""
    if not isinstance(stage, dict) or not consistent_exit(stage):
        return False
    if not {"exit_code", "error", "duration_seconds"} <= stage.keys():
        return False
    duration = stage["duration_seconds"]
    if type(duration) not in (int, float) or not 0 <= duration < math.inf:
        return False
    if stage["status"] == "launch_error":
        if not isinstance(stage["error"], str) or not stage["error"]:
            return False
    elif stage["error"] is not None:
        return False
    bounded = any(k in stage for k in ("max_output_bytes", "stdout_truncated", "stderr_truncated"))
    limit = stage.get("max_output_bytes")
    if bounded and (type(limit) is not int or not 0 <= limit <= 16 * DEFAULT_LIMIT):
        return False
    for stream in ("stdout", "stderr"):
        value = stage.get(stream + "_base64")
        if not isinstance(value, str):
            return False
        try:
            raw = base64.b64decode(value, validate=True)
        except ValueError:
            return False
        if base64.b64encode(raw).decode() != value:
            return False
        if bounded:
            flag = stage.get(stream + "_truncated")
            if type(flag) is not bool or len(raw) > limit or (flag and len(raw) != limit):
                return False
        if stage["status"] == "launch_error" and (raw or truncated(stage)):
            return False
    return not complete or not truncated(stage)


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
        "max_output_bytes": result.max_output_bytes,
        "stdout_truncated": result.stdout_truncated,
        "stderr_truncated": result.stderr_truncated,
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
