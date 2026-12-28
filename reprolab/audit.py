"""Two-stage offline audits of bundled, trusted inputs."""

import hashlib
import json
import time
import uuid
from pathlib import Path

from . import docker
from .diagnostics import audit_findings
from .guidance import analyze
from .records import host_metadata, unique_object, valid_result
from .runner import DEFAULT_LIMIT


FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"
TRUSTED = ("demo.py", "assumptions.py")


def load_config(path: Path) -> dict:
    config = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
    keys = {"image", "fixture", "install", "execute", "install_timeout", "execute_timeout"}
    if not isinstance(config, dict) or set(config) - {"max_output_bytes"} != keys:
        raise ValueError(f"expected {sorted(keys)} and optional max_output_bytes")
    limit = config.get("max_output_bytes", DEFAULT_LIMIT)
    if type(limit) is not int or not 0 <= limit <= DEFAULT_LIMIT:
        raise ValueError("max_output_bytes must be between 0 and 1048576")
    if config["image"] != docker.IMAGE or config["fixture"] not in TRUSTED:
        raise ValueError(f"expected {docker.IMAGE} and a bundled fixture in {TRUSTED}")
    for step in ("install", "execute"):
        args = config[step]
        if (not isinstance(args, list) or not args or
                not all(isinstance(arg, str) and "\0" not in arg for arg in args)
                or not args[0]):
            raise ValueError(f"{step} requires a command and string arguments")
        timeout = config[step + "_timeout"]
        if type(timeout) not in (int, float) or not 0 < timeout <= 300:
            raise ValueError(f"{step}_timeout must be positive and at most 300 seconds")
    return config


def load_inputs(path: Path) -> tuple[dict, str]:
    config = load_config(path)
    source = FIXTURES / config["fixture"]
    if FIXTURES.is_symlink() or source.is_symlink() or not source.is_file():
        raise ValueError("expected a regular bundled fixture")
    return config, source.read_text(encoding="utf-8")


def audit(path: Path) -> dict:
    config, source = load_inputs(path)
    guidance = analyze(source, config["fixture"])
    record = run_audit(config, source)
    record["analysis"] = guidance
    record["diagnostics"] = audit_findings(record)
    return record


def run_audit(config: dict, fixture: str, *, context: dict | None = None,
              image: dict | None = None) -> dict:
    """Run one fresh audit, optionally pinning a previously resolved image."""
    name = "reprolab-" + uuid.uuid4().hex
    record = {
        "schema_version": 1, "kind": "audit", "host": host_metadata(),
        "image": {"requested": config["image"]}, "container_name": name,
        "fixture": config["fixture"], "fixture_sha256": hashlib.sha256(fixture.encode()).hexdigest(),
        "isolation_args": docker.CONTROLS, "container_runtime": None, "cwd": "/tmp",
        "cleanup": {"status": "not_required"}, "error": None,
        "outcome": "infrastructure_error",
    }
    for step in ("install", "execute"):
        record[step] = {"command": config[step], "timeout_seconds": config[step + "_timeout"],
                        "status": "skipped", "reason": "setup incomplete"}

    started = time.perf_counter()
    attempted = False
    current = None
    try:
        record["docker_server"] = docker.docker(
            "version", "--format", "{{.Server.Version}}"
        ).decode().strip()
        record["image"].update(image if image is not None else docker.inspect_image())
        lifetime = config["install_timeout"] + config["execute_timeout"] + 90
        attempted = True
        record["container_id"] = docker.create(name, record["image"]["id"], lifetime)
        record["isolation"] = docker.isolation(name)
        record["container_runtime"] = docker.prepare(name, fixture)
        for step in ("install", "execute"):
            stage_start = time.perf_counter()
            current = record[step]
            current.pop("reason")
            settings = context if step == "execute" else None
            if settings is not None:
                current["context"] = settings
                if current["command"][0] in ("python", "python3"):
                    runtime = record["container_runtime"]
                    version = runtime["python"]
                    if settings["interpreter"] != "/usr/local/bin/python":
                        version = runtime.get("verified_versions", {}).get(settings["interpreter"])
                        if not version:
                            raise docker.DockerError("Unverified interpreter")
                    settings = dict(settings, python_version=version)
            result = docker.stage(name, current["command"], current["timeout_seconds"],
                                  context=settings,
                                  max_output_bytes=config.get("max_output_bytes", DEFAULT_LIMIT))
            if not valid_result(result, complete=False):
                raise docker.DockerError("Inconsistent target result")
            current.update(result)
            current = None
            if record[step]["status"] != "completed" or record[step]["exit_code"] != 0:
                suffix = "timeout" if record[step]["status"] == "timeout" else "failed"
                record["outcome"] = f"{step}_{suffix}"
                break
        else:
            record["outcome"] = "success"
    except (docker.DockerError, ValueError, OSError, KeyboardInterrupt) as exc:
        if isinstance(exc, KeyboardInterrupt):
            record["outcome"] = "interrupted"
        record["error"] = str(exc) or record["outcome"]
        if current is not None:
            current.update(status=record["outcome"], error=record["error"],
                           exit_code=None, attempt_seconds=time.perf_counter() - stage_start)
    finally:
        if attempted:
            try:
                record["cleanup"] = docker.cleanup(name, uncertain="container_id" not in record)
            except KeyboardInterrupt:
                record["outcome"] = "interrupted"
                record["cleanup"] = docker.cleanup(name, uncertain="container_id" not in record)
    if record["execute"]["status"] == "skipped":
        record["execute"]["reason"] = record["outcome"]
    if record["cleanup"]["status"] == "failed":
        record["prior_outcome"] = record["outcome"]
        record["outcome"] = "cleanup_failed"
    record["duration_seconds"] = time.perf_counter() - started
    return record
