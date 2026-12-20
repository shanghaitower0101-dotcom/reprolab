import os
import subprocess
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class ExecutionResult:
    """Evidence from a single attempt to run a command."""

    command: tuple[str, ...]
    status: Literal["completed", "timeout", "launch_error"]
    stdout: bytes
    stderr: bytes
    exit_code: int | None
    duration_seconds: float
    error: str | None


def run_command(
    command: list[str],
    *,
    timeout: float = 30.0,
    cwd: str | os.PathLike[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> ExecutionResult:
    """Run a trusted local command without a shell and capture both streams."""
    if not isinstance(command, list) or not all(isinstance(arg, str) for arg in command):
        raise TypeError("command must be a list of strings")
    if not command or not command[0]:
        raise ValueError("command must include a nonempty executable name")
    if any("\0" in arg for arg in command):
        raise ValueError("command arguments cannot contain null bytes")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise TypeError("timeout must be a number of seconds")
    # Linux poll() takes a signed 32-bit millisecond timeout.
    if not 0 < timeout <= 2_147_483.647:
        raise ValueError("timeout must be positive and at most 2147483.647 seconds")

    if cwd is not None:
        cwd = os.fspath(cwd)
        if not isinstance(cwd, str):
            raise TypeError("cwd must be a text path")
        if not cwd or "\0" in cwd:
            raise ValueError("cwd must be a nonempty path without null bytes")

    child_env = os.environ.copy()
    if env is not None:
        if not isinstance(env, Mapping):
            raise TypeError("env must be a mapping of strings")
        for key, value in env.items():
            if not isinstance(key, str) or not isinstance(value, str):
                raise TypeError("environment keys and values must be strings")
            if not key or "=" in key or "\0" in key or "\0" in value:
                raise ValueError("invalid environment name or value")
            child_env[key] = value

    args = tuple(command)
    start = time.perf_counter()
    try:
        process = subprocess.run(
            args,
            cwd=cwd,
            env=child_env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            timeout=timeout,
            check=False,
            shell=False,
        )
    except subprocess.TimeoutExpired as exc:
        # run() has stopped and waited for the direct child at this point.
        return ExecutionResult(
            command=args,
            status="timeout",
            stdout=exc.stdout or b"",
            stderr=exc.stderr or b"",
            exit_code=None,
            duration_seconds=time.perf_counter() - start,
            error=None,
        )
    except OSError as exc:
        return ExecutionResult(
            command=args,
            status="launch_error",
            stdout=b"",
            stderr=b"",
            exit_code=None,
            duration_seconds=time.perf_counter() - start,
            error=str(exc),
        )

    return ExecutionResult(
        command=args,
        status="completed",
        stdout=process.stdout,
        stderr=process.stderr,
        exit_code=process.returncode,
        duration_seconds=time.perf_counter() - start,
        error=None,
    )
