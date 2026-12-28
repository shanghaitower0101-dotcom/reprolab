"""Review-gated local project inputs. Read a small explicit snapshot once."""

import base64
import hashlib
import json
import os
import re
import stat
from contextlib import ExitStack
from dataclasses import dataclass
from pathlib import Path

from .guidance import analyze

ROOT = "/tmp/project"
MAX_FILES = 64
MAX_FILE = 512 * 1024
MAX_TOTAL = 2 * 1024 * 1024
SUFFIXES = {".py", ".txt", ".csv", ".json", ".toml", ".md"}
EXCLUDED = {"venv", "env", "__pycache__", "node_modules", "site-packages",
            "build", "dist", "cache", "git", "virtualenv"}
SENSITIVE = re.compile(r"(?i)(secret|credential|password|passwd|token|api[_-]?key|"
                       r"private[_-]?key|id_rsa|id_ed25519|auth[_-]?key)")
ASSIGNMENT = re.compile(
    r"""(?im)(?:^|[,{])[ \t]*["']?[\w-]*(?:secret|password|passwd|token|api[_-]?key)["']?[ \t]*[:=]"""
)
TRIAL_FIELDS = {"cwd": set(), "unset": {"key"}, "env": {"key", "value"},
                "timezone": set(), "path": {"key"}, "permissions": {"key"},
                "hash-seed": set(), "python-version": set()}
LIMITS = {"memory_mib": (128, 256), "pids": (16, 64), "cpu_percent": (25, 100)}


def text(value, field, limit=256):
    if (not isinstance(value, str) or not value.strip() or len(value) > limit
            or not value.isprintable()):
        raise ValueError(f"{field} requires printable nonempty text up to {limit} characters")
    return value


def relative(value, field, *, directory=False):
    text(value, field)
    if directory and value == ".":
        return value
    parts = value.split("/")
    if ("\\" in value or ":" in value or len(parts) > 16 or SENSITIVE.search(value)
            or any(not p or p.startswith(".") or p.casefold() in EXCLUDED
                   or len(p.encode()) > 255 for p in parts)):
        raise ValueError(f"unsafe or excluded {field} path")
    if not directory and Path(value).suffix not in SUFFIXES:
        raise ValueError("unsupported project file type")
    return value


def validate_project(config):
    project = config["project"]
    required = {"name", "provenance", "root", "files"}
    if not isinstance(project, dict) or set(project) - {"version"} != required:
        raise ValueError("project requires name, provenance, root, files and optional version")
    for field in ("name", "provenance", "version"):
        if field in project:
            text(project[field], field)
    relative(project["root"], "root", directory=True)
    files = project["files"]
    if not isinstance(files, list) or not 1 <= len(files) <= MAX_FILES:
        raise ValueError(f"project.files must list 1 to {MAX_FILES} files")
    for path in files:
        relative(path, "file")
    if len(set(files)) != len(files) or not any(p.endswith(".py") for p in files):
        raise ValueError("list unique files including at least one .py file")
    cwd = relative(config.get("cwd", "."), "cwd", directory=True)
    if cwd != "." and not any(p.startswith(cwd + "/") for p in files):
        raise ValueError("cwd must be a directory in the snapshot")
    validate_resources(config.get("resources", {}))
    validate_experiments(config, files)
    for step in ("install", "execute"):
        if config[step][0] not in ("python", "python3"):
            raise ValueError(f"{step} must start with python or python3")
        if len(config[step]) > 128 or len(json.dumps(config[step])) > 32768:
            raise ValueError(f"{step} arguments too large")


def validate_resources(resources):
    if not isinstance(resources, dict) or resources.keys() - LIMITS.keys():
        raise ValueError("resources accepts memory_mib, pids and cpu_percent only")
    for key, value in resources.items():
        low, high = LIMITS[key]
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"{key} must be an integer from {low} to {high}")


def validate_experiments(config, files):
    env = config.get("env", {})
    if not isinstance(env, dict) or len(env) > 32:
        raise ValueError("env must be a map of up to 32 overrides")
    for key, value in env.items():
        if (not re.fullmatch(r"[A-Z_][A-Z_0-9]{0,63}", key) or SENSITIVE.search(key)
                or key.startswith(("LD_", "PYTHON", "PIP_", "DOCKER_", "BASH_"))
                or key.endswith("_PROXY") or key in ("HOME", "PATH", "TZ", "ENV", "TMPDIR")):
            raise ValueError("unsafe or reserved project environment key")
        text(value, "env value", 512)
    trials = config.get("experiments", {})
    if not isinstance(trials, dict) or trials.keys() - TRIAL_FIELDS.keys():
        raise ValueError("experiments must map supported trial IDs to settings")
    for name, options in trials.items():
        fields = TRIAL_FIELDS[name]
        if not isinstance(options, dict) or set(options) - {"expected"} != fields:
            raise ValueError(f"{name} requires {sorted(fields)} and optional expected")
        if "expected" in options and options["expected"] not in (
            "unchanged", "changed_output", "execution_failure", "timeout"
        ):
            raise ValueError(f"invalid expected outcome for {name}")
        if "key" in fields:
            key = text(options["key"], f"{name}.key")
            if key not in env:
                raise ValueError(f"{name}.key must select an explicit env override")
            if name == "env" and text(options["value"], "env.value", 512) == env[key]:
                raise ValueError("env trial must change the baseline value")
            if name == "path" and env[key] not in {ROOT + "/" + p for p in files}:
                raise ValueError("path trial must select an allowlisted /tmp/project input")
            if name == "permissions" and env[key] != "/tmp/output":
                raise ValueError("permissions requires a variable pointing to /tmp/output")
    if len(json.dumps(env)) > 32768:
        raise ValueError("serialized env exceeds 32 KiB")


def context(config):
    settings = {"cwd": str(Path(ROOT) / config.get("cwd", ".")), "output_mode": "0700",
                "interpreter": "/usr/local/bin/python",
                "env": {"TZ": "UTC0", "PYTHONHASHSEED": "1", **config.get("env", {})}}
    path_trial = config.get("experiments", {}).get("path")
    if path_trial:
        settings["path_input"] = settings["env"][path_trial["key"]]
    return settings


def read_file(root_fd, name, remaining):
    # Walk from open directory handles. Never follow links, even on a rename.
    with ExitStack() as stack:
        parent = root_fd
        parts = name.split("/")
        for part in parts[:-1]:
            parent = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            stack.callback(os.close, parent)
        info = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("project entries must be regular files without links")
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        stream = stack.enter_context(os.fdopen(fd, "rb"))
        actual = os.fstat(fd)
        if not os.path.samestat(info, actual) or actual.st_nlink != 1:
            raise ValueError("project file changed during selection")
        limit = min(remaining, MAX_FILE)
        data = stream.read(limit + 1)
        if len(data) > limit:
            raise ValueError("project exceeds file or total transfer size limit")
        if len(data) != actual.st_size or os.fstat(fd).st_ctime_ns != actual.st_ctime_ns:
            raise ValueError("project file changed during capture")
    source = data.decode("utf-8")
    if "\0" in source or "PRIVATE KEY-----" in source or ASSIGNMENT.search(source):
        raise ValueError("binary or potentially sensitive project content")
    return data


@dataclass(frozen=True)
class Snapshot:
    payload: bytes
    identity: dict
    analysis: dict


def snapshot(path: Path, config: dict) -> Snapshot:
    project = config["project"]
    files = {}
    total = 0
    root = path.parent / project["root"]
    with ExitStack() as stack:
        fd = os.open("/", os.O_DIRECTORY)
        stack.callback(os.close, fd)
        for part in root.absolute().parts[1:]:
            fd = os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            stack.callback(os.close, fd)
        for name in sorted(project["files"]):
            data = read_file(fd, name, MAX_TOTAL - total)
            files[name] = data
            total += len(data)
    manifest = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    payload = {name: base64.b64encode(data).decode() for name, data in files.items()}
    identity = {k: project[k] for k in ("name", "version", "provenance") if k in project}
    identity.update(files=manifest, size_bytes=total,
                    source_sha256=hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest(),
                    config_sha256=hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
                    limitations=["Trusted local snapshot only. Provenance is supplied by the reviewer.",
                                 "A changed stream alone does not establish a defect."])
    analysis = {"status": "parsed", "hints": []}
    for name, data in files.items():
        if name.endswith(".py"):
            result = analyze(data.decode(), name)
            analysis["hints"].extend(dict(h, source=name) for h in result["hints"])
            if result.get("error"):
                analysis["status"] = "parse_error"
                analysis.setdefault("error", dict(result["error"], source=name))
    return Snapshot(json.dumps(payload).encode(), identity, analysis)
