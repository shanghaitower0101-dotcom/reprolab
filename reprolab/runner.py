import os
import selectors
import signal
import subprocess
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal


DEFAULT_LIMIT = 1024 * 1024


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
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    max_output_bytes: int = DEFAULT_LIMIT


def run_command(
    command: list[str],
    *,
    timeout: float = 30.0,
    cwd: str | os.PathLike[str] | None = None,
    env: Mapping[str, str] | None = None,
    max_output_bytes: int = DEFAULT_LIMIT,
    stdin: int = subprocess.DEVNULL,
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

    if type(max_output_bytes) is not int:
        raise TypeError("max_output_bytes must be an integer")
    if not 0 <= max_output_bytes <= 16 * DEFAULT_LIMIT:
        raise ValueError("max_output_bytes must be between 0 and 16777216")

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
        process = subprocess.Popen(
            args,
            cwd=cwd,
            env=child_env,
            stdin=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
            shell=False,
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
            max_output_bytes=max_output_bytes,
        )

    streams = [bytearray(), bytearray()]
    truncated = [False, False]
    deadline = start + timeout
    status = "completed"
    with process:
        try:
            # Drain both pipes through EOF, even once their retained prefixes are full.
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ, 0)
                selector.register(process.stderr, selectors.EVENT_READ, 1)
                while selector.get_map():
                    remaining = deadline - time.perf_counter()
                    if remaining <= 0:
                        raise subprocess.TimeoutExpired(args, timeout)
                    for key, _ in selector.select(remaining):
                        chunk = os.read(key.fd, 65536)
                        if not chunk:
                            selector.unregister(key.fd)
                            continue
                        index = key.data
                        room = max_output_bytes - len(streams[index])
                        streams[index].extend(chunk[:room])
                        truncated[index] |= len(chunk) > room
            # A process can close both pipes long before exiting.
            process.wait(timeout=max(0, deadline - time.perf_counter()))
        except subprocess.TimeoutExpired:
            status = "timeout"
        finally:
            # Keep the leader unreaped until the group signal, including on interruption.
            if process.returncode is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass

    return ExecutionResult(
        command=args,
        status=status,
        stdout=bytes(streams[0]),
        stderr=bytes(streams[1]),
        exit_code=process.returncode if status == "completed" else None,
        duration_seconds=time.perf_counter() - start,
        error=None,
        stdout_truncated=truncated[0],
        stderr_truncated=truncated[1],
        max_output_bytes=max_output_bytes,
    )
