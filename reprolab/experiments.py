"""AssumptionBreaker comparisons for trusted Docker audit configurations."""

from copy import deepcopy
from dataclasses import asdict, dataclass
from pathlib import Path

from . import projects
from .audit import load_inputs, run_audit
from .diagnostics import experiment_findings
from .guidance import analyze
from .records import stage_outcome, valid_result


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


def comparable(run):
    if "project" in run:
        project = run["project"]
        if (not isinstance(project, dict) or not project.get("source_sha256")
                or not project.get("config_sha256") or run.get("transfer_verified") is not True):
            return False
    elif not run.get("fixture_sha256"):
        return False
    return (isinstance(run.get("image"), dict) and run["image"].get("id")
            and isinstance(run.get("isolation"), dict) and run["isolation"]
            and isinstance(run.get("container_runtime"), dict) and run["container_runtime"].get("python")
            and isinstance(run.get("cleanup"), dict) and run["cleanup"].get("status") == "absent"
            and all(valid_result(run.get(step)) for step in ("install", "execute")))


def compare(baseline: dict, trial: dict) -> dict:
    """Base64 is canonical in our records, so equality compares exact captured bytes."""
    changes = [
        f"{step}.{field}" for step in ("install", "execute") for field in EVIDENCE
        if isinstance(baseline.get(step), dict) and isinstance(trial.get(step), dict)
        and baseline[step].get(field) != trial[step].get(field)
    ]
    outcome = trial.get("outcome")
    if not isinstance(outcome, str):
        finding = "inconclusive"
    elif outcome in INFRA:
        finding = "infrastructure_failure"
    elif (baseline.get("project") != trial.get("project")
          or baseline.get("fixture_sha256") != trial.get("fixture_sha256")):
        finding = "inconclusive"
    elif (baseline.get("outcome") != "success" or outcome == "interrupted" or any(
        baseline.get(key) is None or baseline.get(key) != trial.get(key)
        for key in ("image", "isolation", "container_runtime")
    )):
        finding = "inconclusive"
    elif not comparable(baseline) or not comparable(trial):
        return {"finding": "inconclusive", "changed_fields": changes,
                "reason": "Missing, invalid or truncated stage evidence"}
    elif (baseline["install"]["exit_code"] != 0 or baseline["execute"]["exit_code"] != 0
          or trial["install"]["exit_code"] != 0
          or outcome != stage_outcome("execute", trial["execute"])):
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


def project_variations(config):
    variations = {}
    for name, options in config.get("experiments", {}).items():
        key = options.get("key")
        if name == "unset":
            variations[name] = Variation(f"Remove {key}", key, None)
        elif name == "env":
            variations[name] = Variation(f"Change {key}", key, options["value"])
        elif name == "path":
            variations[name] = Variation("Select the same input under a Unicode name with a space",
                                         key, "/tmp/sample café.txt")
        else:
            variations[name] = VARIATIONS[name]
    return variations


def assessment(expected, finding):
    if finding not in ("execution_failure", "timeout", "changed_output", "unchanged"):
        return "not_evaluated"
    if expected is None:
        return "unspecified"
    return "as_expected" if expected == finding else "review_needed"


def experiment(path: Path, selected: list[str] | None = None, *, pinned_image: dict | None = None,
               trusted_project=False) -> dict:
    config, fixture = load_inputs(path, trusted_project=trusted_project)
    project = isinstance(fixture, projects.Snapshot)
    variations = project_variations(config) if project else VARIATIONS
    ids = list(dict.fromkeys(selected or variations))
    if not ids or any(key not in variations for key in ids):
        raise ValueError("select at least one experiment declared in the configuration")
    guidance = fixture.analysis if project else analyze(fixture, config["fixture"])
    settings = projects.context(config) if project else BASELINE
    baseline = run_audit(config, fixture, context=settings, image=pinned_image)
    record = {
        "kind": "experiment", "schema_version": 1, "selected": ids,
        "baseline": baseline, "baseline_repeat": None, "baseline_check": None,
        "outcome": baseline["outcome"], "trials": [],
    }
    image = baseline["image"]
    if project:
        record["project"] = fixture.identity
    if baseline["outcome"] == "success":
        repeat = run_audit(config, fixture, context=settings, image=image)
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
        variation = variations[key]
        context = deepcopy(settings)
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
    if project:
        for item in record["trials"]:
            item["expected"] = config["experiments"][item["id"]].get("expected")
            item["assessment"] = assessment(item["expected"], item["finding"])
    record["analysis"] = guidance
    record["diagnostics"] = experiment_findings(record)
    return record
