"""Docker CLI operations for disposable, trusted Python fixture audits."""

import json
import re
import time
from pathlib import Path

from .records import unique_object, valid_result
from .runner import DEFAULT_LIMIT, run_command


IMAGE = "python:3.12-slim"
CONTROLS = [
    "--network=none", "--user=65534:65534", "--cap-drop=ALL",
    "--security-opt=no-new-privileges", "--read-only",
    "--tmpfs=/tmp:rw,nosuid,nodev,noexec,size=96m,mode=1777",
    "--shm-size=8m", "--cpus=1", "--memory=256m", "--memory-swap=256m",
    "--pids-limit=64", "--workdir=/tmp", "--env=HOME=/tmp",
    "--env=PYTHONDONTWRITEBYTECODE=1", "--env=PIP_NO_INDEX=1",
    # Docker clients can inject proxy URLs from their configuration.
    *[f"--env={key}=" for proxy in ("HTTP_PROXY", "HTTPS_PROXY", "FTP_PROXY",
                                    "NO_PROXY", "ALL_PROXY") for key in (proxy, proxy.lower())],
]

# Compare the daemon's effective configuration before starting PID 1.
EXPECTED = {
    "user": "65534:65534", "NetworkMode": "none", "ReadonlyRootfs": True,
    "CapDrop": ["ALL"], "SecurityOpt": ["no-new-privileges"],
    "Memory": 256 * 1024**2, "MemorySwap": 256 * 1024**2,
    "NanoCpus": 10**9, "PidsLimit": 64, "ShmSize": 8 * 1024**2,
    "Tmpfs": {"/tmp": "rw,nosuid,nodev,noexec,size=96m,mode=1777"}, "AutoRemove": True,
}


class DockerError(RuntimeError):
    """The Docker operation did not produce a verified target result."""


def docker(*args: str, timeout: float = 20) -> bytes:
    # Two 1 MiB target streams expand to about 2.7 MiB in the JSON envelope.
    result = run_command(["docker", *args], timeout=timeout, max_output_bytes=4 * DEFAULT_LIMIT)
    if result.stdout_truncated or result.stderr_truncated:
        raise DockerError(f"docker {args[0]} response exceeded transport limit")
    if result.exit_code != 0:
        detail = result.error or result.stderr.decode(errors="replace").strip()
        raise DockerError(f"docker {args[0]} ({result.status}): {detail or result.exit_code}")
    return result.stdout


def inspect_image() -> dict:
    try:
        info = json.loads(docker("image", "inspect", IMAGE))[0]
        digest = next(d for d in info["RepoDigests"] if d.startswith("python@sha256:"))
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", info["Id"]) or info["Config"].get("Volumes"):
            raise DockerError("Expected an immutable image ID and no image volumes")
        return {"id": info["Id"], "digest": digest, "architecture": info["Architecture"],
                "os": info["Os"]}
    except (DockerError, StopIteration, KeyError, IndexError, TypeError, ValueError) as exc:
        raise DockerError(f"Required local image {IMAGE} with digest unavailable: {exc}") from exc


def create(name: str, image_id: str, lifetime: float) -> str:
    # The finite PID 1 lifetime also bounds orphaned workloads if the client dies.
    return docker(
        "create", "--name", name, "--label", f"reprolab.audit={name}",
        "--pull=never", "--rm", *CONTROLS, "--entrypoint=python", image_id,
        "-I", "-c", "import sys,time; time.sleep(float(sys.argv[1]))", str(lifetime),
    ).decode().strip()


def isolation(name: str) -> dict:
    try:
        info = json.loads(docker("inspect", "--type=container", name))[0]
        host = info["HostConfig"]
        if (host["Privileged"] is not False or host.get("Binds") or host.get("Mounts")
                or host.get("CapAdd") or host.get("Devices") or host.get("VolumesFrom")
                or info.get("Mounts") or host.get("PidMode") == "host"
                or host.get("IpcMode") == "host"):
            raise DockerError("Unexpected privileges or mounts")
        actual = {k: host[k] for k in EXPECTED if k != "user"}
        actual["user"] = info["Config"]["User"]
        for key, expected in EXPECTED.items():
            if type(actual[key]) is not type(expected) or actual[key] != expected:
                raise DockerError(f"Unexpected isolation setting: {key}")
        return actual
    except (IndexError, KeyError, TypeError, ValueError) as exc:
        raise DockerError("Invalid container inspection response") from exc


def prepare(name: str, fixture: str) -> dict:
    docker("start", name)
    # Only these files cross the boundary. No host bind mounts or Docker socket.
    setup = """
import json, pathlib, platform, sys, shutil, subprocess
pathlib.Path('fixture.py').write_text(sys.argv[1], encoding='utf-8')
versions = {}
for minor in range(10, 16):
    path = shutil.which(f'python3.{minor}')
    if not path or minor == sys.version_info.minor:
        continue
    probe = subprocess.run([path, '-I', '-c', 'import platform; print(platform.python_version())'],
                           capture_output=True, timeout=2)
    version = probe.stdout.decode().strip()
    if probe.returncode == 0 and version.startswith(f'3.{minor}.'):
        versions[path] = version
print(json.dumps(dict(python=platform.python_version(), executable=sys.executable,
                      system=platform.system(), machine=platform.machine(),
                      alternate_python=list(versions), verified_versions=versions)))
"""
    runtime = json.loads(docker("exec", name, "python", "-I", "-c", setup, fixture),
                         object_pairs_hook=unique_object)
    if not isinstance(runtime, dict) or not isinstance(runtime.get("verified_versions"), dict):
        raise DockerError("Invalid runtime probe")
    versions = runtime["verified_versions"]
    primary = runtime.get("python")
    if (not isinstance(primary, str) or not re.fullmatch(r"3\.12\.\d+", primary)
            or runtime.get("alternate_python") != list(versions)):
        raise DockerError("Unexpected primary Python or alternate list")
    for path, version in versions.items():
        if (not isinstance(version, str) or not re.fullmatch(r"3\.1[01345]\.\d+", version)
                or not Path(path).is_absolute() or Path(path).name != "python" + version.rsplit(".", 1)[0]):
            raise DockerError("Unverified alternate interpreter identity")
    return runtime


# A successful exec transports a target result, including nonzero target exits.
# Failure of exec itself is always a Docker error.
STAGE = """
import base64, json, sys
from pathlib import Path
context = json.loads(sys.argv[2])
cwd = None
if context is not None:
    cwd = context['cwd']
    Path('/tmp/other').mkdir()
    output = Path('/tmp/output')
    output.mkdir()
    output.chmod(int(context['output_mode'], 8))
    for key, value in context['env'].items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value
    if context['interpreter']:
        tools = Path('/tmp/interpreter')
        tools.mkdir()
        for name in ('python', 'python3'):
            (tools / name).symlink_to(context['interpreter'])
        os.environ['PATH'] = str(tools) + ':' + os.environ['PATH']
        if 'python_version' in context:
            probe = run_command([sys.argv[4], '-I', '-c',
                                 'import platform; print(platform.python_version())'], timeout=3)
            if probe.exit_code != 0 or probe.stdout.decode().strip() != context['python_version']:
                raise RuntimeError('Selected Python interpreter did not match the probe')
r = run_command(sys.argv[4:], timeout=float(sys.argv[1]), cwd=cwd,
                max_output_bytes=int(sys.argv[3]))
print(json.dumps(dict(status=r.status, exit_code=r.exit_code, error=r.error,
    duration_seconds=r.duration_seconds,
    max_output_bytes=r.max_output_bytes, stdout_truncated=r.stdout_truncated,
    stderr_truncated=r.stderr_truncated,
    stdout_base64=base64.b64encode(r.stdout).decode('ascii'),
    stderr_base64=base64.b64encode(r.stderr).decode('ascii'))))
"""


def stage(name: str, command: list[str], timeout: float, *, context: dict | None = None,
          max_output_bytes: int = DEFAULT_LIMIT) -> dict:
    runner = Path(__file__).with_name("runner.py").read_text(encoding="utf-8")
    raw = docker("exec", name, "python", "-I", "-c", runner + STAGE, str(timeout),
                 json.dumps(context), str(max_output_bytes), *command, timeout=timeout + 10)
    try:
        result = json.loads(raw, object_pairs_hook=unique_object)
    except (ValueError, RecursionError) as exc:
        raise DockerError("Invalid stage JSON") from exc
    fields = {"status", "exit_code", "error", "duration_seconds", "stdout_base64",
              "stderr_base64", "stdout_truncated", "stderr_truncated", "max_output_bytes"}
    if (not valid_result(result, complete=False) or set(result) != fields
            or result["max_output_bytes"] != max_output_bytes):
        raise DockerError("Invalid stage response")
    return result


def cleanup(name: str, *, uncertain=False) -> dict:
    """Force removal, then independently verify absence, including stopped containers."""
    errors = []

    def remaining():
        return docker("ps", "-aq", "--filter", f"label=reprolab.audit={name}", timeout=5).strip()

    for attempt in range(2):
        if attempt or uncertain:
            time.sleep(0.25 * (attempt + 1))
        try:
            # A timed-out create may still be completing. Never remove an
            # unrelated container on the strength of an attempted name alone.
            if uncertain and not remaining():
                if attempt:
                    return {"status": "absent", "errors": errors}
                continue
            docker("rm", "-f", "-v", name, timeout=5)
        except DockerError as exc:
            errors.append(str(exc))
            if uncertain:
                continue
        try:
            if not remaining():
                return {"status": "absent", "errors": errors}
        except DockerError as exc:
            errors.append(str(exc))
    return {"status": "failed", "errors": errors or ["Container still present"]}
