"""AssumptionBreaker comparisons for trusted Docker audit configurations."""

from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path

from .audit import load_inputs, run_audit
from .diagnostics import experiment_findings
from .guidance import analyze


BASELINE = {
    "cwd": "/tmp",
    "output_mode": "0700",
    "interpreter": "/usr/local/bin/python",
    "env": {
        "REPROLAB_PROFILE": "default",
        "REPROLAB_LABEL": "blue",
        "REPROLAB_INPUT": "/tmp/input.txt",
        "TZ": "UTC0",
        "PYTHONHASHSEED": "1",
    },
}


@dataclass(frozen=True)
class Variation:
    description: str
    factor: str
    modified: str | None


VARIATIONS = {
    "cwd": Variation("Start in an empty directory", "cwd", "/tmp/other"),
    "unset": Variation("Remove the profile variable", "REPROLAB_PROFILE", None),
    "env": Variation("Change the label", "REPROLAB_LABEL", "green"),
    "timezone": Variation("Use UTC+09 instead of UTC", "TZ", "JST-9"),
    "path": Variation("Read an equivalent Unicode path with a space",
                      "REPROLAB_INPUT", "/tmp/sample café.txt"),
    "permissions": Variation("Remove write permission on /tmp/output", "output_mode", "0500"),
    "hash-seed": Variation("Change Python string hashing", "PYTHONHASHSEED", "2"),
    "python-version": Variation("Select another installed Python minor", "interpreter", None),
}

INFRA = {"infrastructure_error", "cleanup_failed"}
EVIDENCE = ("status", "exit_code", "stdout_base64", "stderr_base64", "error")


def compare(baseline: dict, trial: dict) -> dict:
    """Base64 is canonical in our records, so equality compares exact captured bytes."""
    changes = [
        f"{step}.{field}" for step in ("install", "execute") for field in EVIDENCE
        if baseline[step].get(field) != trial[step].get(field)
    ]
    outcome = trial["outcome"]
    if outcome in INFRA:
        finding = "infrastructure_failure"
    elif outcome == "interrupted" or any(
        baseline[key] != trial[key] for key in ("image", "isolation", "fixture_sha256",
                                                 "container_runtime")
    ):
        finding = "inconclusive"
    elif any(field.startswith("install.") for field in changes):
        # Perturbations are applied after installation, so this is a confounder.
        finding = "inconclusive"
    elif outcome == "execute_timeout":
        finding = "timeout"
    elif outcome == "execute_failed":
        finding = "execution_failure"
    elif outcome != "success":
        finding = "inconclusive"
    else:
        finding = "changed_output" if changes else "unchanged"
    return {"finding": finding, "changed_fields": changes}


def experiment(path: Path, selected: list[str] | None = None, *, pinned_image: dict | None = None) -> dict:
    config, fixture = load_inputs(path)
    ids = list(dict.fromkeys(selected or VARIATIONS))
    if any(key not in VARIATIONS for key in ids):
        raise ValueError("unknown experiment")
    guidance = analyze(fixture, config["fixture"])
    baseline = run_audit(config, fixture, context=BASELINE, image=pinned_image)
    record = {
        "kind": "experiment", "schema_version": 1, "selected": ids,
        "baseline": baseline, "baseline_repeat": None, "baseline_check": None,
        "outcome": baseline["outcome"], "trials": [],
    }
    image = baseline["image"]
    if baseline["outcome"] == "success":
        repeat = run_audit(config, fixture, context=BASELINE, image=image)
        record["baseline_repeat"] = repeat
        check = compare(baseline, repeat)
        record["baseline_check"] = check
        if repeat["outcome"] in INFRA | {"interrupted"}:
            record["outcome"] = repeat["outcome"]
        elif check["finding"] != "unchanged":
            record["outcome"] = "unstable_baseline"
        else:
            record["outcome"] = "completed"
    elif baseline["outcome"] not in INFRA | {"interrupted"}:
        record["outcome"] = "failed_baseline"

    for key in ids:
        variation = VARIATIONS[key]
        context = deepcopy(BASELINE)
        target = context if variation.factor in context else context["env"]
        item = {"id": key, **asdict(variation), "baseline_value": target[variation.factor],
                "baseline_ref": "baseline", "audit": None, "finding": "skipped"}
        record["trials"].append(item)
        if record["outcome"] != "completed":
            item["reason"] = record["outcome"]
            continue
        if key == "python-version":
            alternatives = baseline["container_runtime"]["alternate_python"]
            if not alternatives or config["execute"][0] not in ("python", "python3"):
                item["reason"] = "No applicable second Python minor in the approved image"
                continue
            item["modified"] = alternatives[0]
        target[variation.factor] = item["modified"]
        trial = run_audit(config, fixture, context=context, image=image)
        item["audit"] = trial
        item.update(compare(baseline, trial))
        if trial["outcome"] in INFRA | {"interrupted"}:
            record["outcome"] = trial["outcome"]
    record["analysis"] = guidance
    record["diagnostics"] = experiment_findings(record)
    return record
