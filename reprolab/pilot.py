"""Fixed synthetic pilot. Only the bundled configurations can be collected."""

import hashlib
import signal
from dataclasses import asdict
from pathlib import Path

from . import docker
from .audit import FIXTURES, load_inputs
from .experiments import BASELINE, INFRA, VARIATIONS, experiment
from .records import host_metadata, write_json


MODES = ("sensitive", "robust", "wait")
FACTORS = ("cwd", "unset", "env", "timezone", "path", "permissions", "hash-seed", "python-version")
IMAGE_ID = "sha256:d348349087e79cfc52b4a3eda389c62ff9cee8f71f01cafb9e0f4e3e7eb70c14"
SOURCE_HASH = "f8aa6f1afa3834bcb1003ff325e9f157975145185189789fb514c077dbae1862"
PROTOCOL_HASH = "2051b857edd17e18d4ad6c2e9ddaa55395637fc92520b3aaba6e572e3bfb753b"


def expected(mode, factor):
    if factor == "python-version":
        return None
    if mode == "sensitive":
        if factor in ("cwd", "unset", "permissions"):
            return "execution_failure"
        return "changed_output"
    if mode == "wait" and factor == "unset":
        return "timeout"
    return "unchanged"


def schedule():
    for repeat, direction in ((1, 1), (2, -1)):
        for mode in MODES[::direction]:
            yield f"{repeat}-{mode}", mode, list(FACTORS[::direction])


def configuration(mode):
    return {
        "fixture": "assumptions.py", "image": docker.IMAGE,
        "install": ["python", "/tmp/fixture.py", "prepare"],
        "execute": ["python", "/tmp/fixture.py", mode],
        "install_timeout": 10, "execute_timeout": 1 if mode == "wait" else 5,
    }


def collect(directory: Path) -> bool:
    if directory.exists():
        raise FileExistsError(directory)
    protocol = (FIXTURES.parent / "docs/PILOT_PROTOCOL.md").read_bytes()
    if hashlib.sha256(protocol).hexdigest() != PROTOCOL_HASH:
        raise ValueError("pilot protocol 1 hash mismatch")
    image = docker.inspect_image()
    if image["id"] != IMAGE_ID or image["digest"] != "python@" + IMAGE_ID:
        raise docker.DockerError("local image differs from the approved pilot image")
    for mode in MODES:
        config, source = load_inputs(FIXTURES / f"{mode}.json")
        if config != configuration(mode) or hashlib.sha256(source.encode()).hexdigest() != SOURCE_HASH:
            raise ValueError("pilot inputs differ from protocol 1")

    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    write_json(directory / "manifest.json", {
        "protocol_sha256": PROTOCOL_HASH,
        "protocol": 1, "image": image, "fixture_sha256": SOURCE_HASH,
        "host": host_metadata(), "controls": docker.CONTROLS, "baseline": BASELINE,
        "variations": {k: asdict(VARIATIONS[k]) for k in FACTORS},
        "schedule": list(schedule()),
        "configs": {m: configuration(m) for m in MODES},
        "expected": {m: {f: expected(m, f) for f in FACTORS} for m in MODES},
    })
    for key, mode, factors in schedule():
        print(f"Collecting {key}", flush=True)
        record = experiment(FIXTURES / f"{mode}.json", factors, pinned_image=image)
        write_json(directory / f"{key}.json", record)
        if record["outcome"] in INFRA | {"interrupted"}:
            print(f"Collection stopped at {key} ({record['outcome']})")
            return False
    return True


def pilot_cli(options):
    if options.operation == "collect":
        previous = signal.signal(signal.SIGTERM, signal.default_int_handler)
        try:
            return 0 if collect(options.directory) else 125
        finally:
            signal.signal(signal.SIGTERM, previous)

    from .pilot_stats import extract, read_json, summarize

    if options.source.is_dir():
        observations = extract(options.source)
    else:
        observations = read_json(options.source)
    stats = summarize(observations)
    if options.observations:
        if not options.source.is_dir() or options.output.resolve() == options.observations.resolve():
            raise ValueError("export observations from raw records to a distinct path")
        if options.output.exists():
            raise ValueError("output already exists")
        write_json(options.observations, observations)
    write_json(options.output, stats)
    print(f"Eligible pairs: {stats['overall']['eligible']} / {stats['overall']['planned']}")
    return 0
