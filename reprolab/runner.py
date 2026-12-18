import math
import subprocess
import time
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


def run_command(command: list[str], *, timeout: float = 30.0) -> ExecutionResult:
    """Run a trusted local command without a shell and capture both streams."""
    if not isinstance(command, list) or not all(isinstance(arg, str) for arg in command):
        raise TypeError("command must be a list of strings")
    if not command or not command[0]:
        raise ValueError("command must include a nonempty executable name")
    if any("\0" in arg for arg in command):
        raise ValueError("command arguments cannot contain null bytes")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise TypeError("timeout must be a number of seconds")
    if not math.isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be positive and finite")

    args = tuple(command)
    start = time.perf_counter()
    try:
        process = subprocess.run(
            args,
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
