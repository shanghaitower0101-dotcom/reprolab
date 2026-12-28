"""Reduce private Docker evidence to repeatable, aggregate-only pilot statistics."""

import base64
import json
import math
import statistics
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

from . import docker
from .experiments import BASELINE, INFRA, VARIATIONS, compare
from .pilot import (FACTORS, IMAGE_ID, MODES, PROTOCOL_HASH, SOURCE_HASH,
                    configuration, expected, schedule)
from .records import unique_object, valid_result


RESULTS = ("execution_failure", "timeout", "changed_output", "unchanged")
EXCLUDED = ("infrastructure_failure", "failed_baseline", "unstable", "missing",
            "inconclusive", "skipped", "unscored")


def require(valid):
    if not valid:
        raise ValueError("invalid or duplicate pilot evidence")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def version_one(record, kind):
    return (isinstance(record, dict) and record.get("kind") == kind
            and type(record.get("schema_version")) is int and record["schema_version"] == 1)


def valid_time(value):
    return type(value) in (float, int) and 0 <= value < math.inf


def residual(run):
    times = [part.get("duration_seconds") for part in (run, run["install"], run["execute"])]
    if all(map(valid_time, times)):
        seconds = times[0] - times[1] - times[2]
        if seconds >= 0:
            return round(seconds * 1000, 3)
    return None


def signature(run, mode, context):
    """Match raw streams privately. Export only ordinal equivalence groups."""
    cfg = configuration(mode)
    require(version_one(run, "audit") and run.get("container_id"))
    require(run["fixture_sha256"] == SOURCE_HASH and run["image"]["id"] == IMAGE_ID
            and run["image"]["digest"] == "python@" + IMAGE_ID)
    require(run["isolation_args"] == docker.CONTROLS and run["cleanup"]["status"] == "absent")
    require(run["fixture"] == cfg["fixture"] and run["execute"]["context"] == context)
    require(run["isolation"] == docker.EXPECTED
            and run["container_runtime"]["python"].startswith("3.12."))
    values = [run["isolation"], run["container_runtime"]]
    for step in ("install", "execute"):
        data = run[step]
        require(valid_result(data))
        require(data["command"] == cfg[step] and data["timeout_seconds"] == cfg[step + "_timeout"])
        status, code = data["status"], data["exit_code"]
        values.extend((status, code, data["error"]))
        for stream in ("stdout_base64", "stderr_base64"):
            values.append(base64.b64decode(data[stream], validate=True))
    require(run["install"]["exit_code"] == 0)
    require(run["outcome"] == ("success" if code == 0 else
                               "execute_timeout" if status == "timeout" else "execute_failed"))
    return values


def reduce_experiment(record, mode, factors, groups, seen):
    require(version_one(record, "experiment")
            and record["selected"] == factors and isinstance(record["trials"], list))
    trials = {}
    for item in record["trials"]:
        require(isinstance(item, dict))
        key = item.get("id")
        require(key in factors and key not in trials)
        trials[key] = item
    # Preserve missing slots while rejecting reordered observations.
    require(list(trials) == [key for key in factors if key in trials])
    base, repeat = record.get("baseline"), record.get("baseline_repeat")
    for run in [base, repeat, *(item.get("audit") for item in trials.values())]:
        if run and "container_id" in run:
            cid = run["container_id"]
            require(isinstance(cid, str) and cid and cid not in seen)
            seen.add(cid)

    def group(run, context):
        value = signature(run, mode, context)
        if value not in groups:
            groups.append(value)
        return groups.index(value) + 1

    def exclude(reason):
        return {key: {"result": reason} for key in FACTORS}

    if any(r and r["outcome"] in INFRA | {"interrupted"} for r in (base, repeat)):
        return exclude("infrastructure_failure")
    if not base:
        return exclude("missing")
    if base["outcome"] != "success":
        return exclude("failed_baseline")
    if not repeat or not record.get("baseline_check"):
        return exclude("missing")
    if repeat["outcome"] != "success" or record["baseline_check"]["finding"] != "unchanged":
        return exclude("unstable")
    baseline_group = group(base, BASELINE)
    if group(repeat, BASELINE) != baseline_group:
        return exclude("unstable")
    require(record["baseline_check"] == compare(base, repeat))
    require(record.get("outcome") in INFRA | {"completed", "interrupted"})
    stopped = None
    for item in trials.values():
        run = item.get("audit")
        if stopped:
            require(run is None and item["finding"] == "skipped")
        if run and run.get("outcome") in INFRA | {"interrupted"}:
            stopped = run["outcome"]
    if stopped:
        require(record["outcome"] == stopped)
    elif len(trials) == len(factors):
        require(record["outcome"] == "completed")

    rows = {}
    for key in FACTORS:
        item = trials.get(key)
        if not item:
            continue
        result = item["finding"]
        run = item.get("audit")
        require(result in RESULTS + ("skipped", "inconclusive", "infrastructure_failure"))
        if result == "skipped":
            require(run is None)
            rows[key] = {"result": "skipped"}
        elif not run:
            rows[key] = {"result": "missing"}
        elif run["outcome"] in INFRA | {"interrupted"}:
            require(result in ("infrastructure_failure", "inconclusive"))
            rows[key] = {"result": "infrastructure_failure"}
        elif result == "inconclusive":
            require(compare(base, run)["finding"] == "inconclusive")
            rows[key] = {"result": "inconclusive"}
        else:
            variation = VARIATIONS[key]
            context = deepcopy(BASELINE)
            target = context if variation.factor in context else context["env"]
            require(item["factor"] == variation.factor and item["baseline_ref"] == "baseline"
                    and item["baseline_value"] == target[variation.factor])
            if key == "python-version":
                require(item["modified"] in base["container_runtime"].get("verified_versions", {}))
            else:
                require(item["modified"] == variation.modified)
            target[variation.factor] = item["modified"]
            check = compare(base, run)
            require(result in RESULTS and result == check["finding"]
                    and item["changed_fields"] == check["changed_fields"])
            if key == "python-version":
                signature(run, mode, context)
                rows[key] = {"result": "unscored"}
                continue
            rows[key] = {"result": result, "baseline_group": baseline_group,
                         "trial_group": group(run, context), "overhead_ms": residual(run)}
    return rows


def extract(directory: Path):
    manifest = read_json(directory / "manifest.json")
    require(type(manifest["protocol"]) is int and manifest["protocol"] == 1
            and manifest.get("protocol_sha256") == PROTOCOL_HASH
            and manifest["image"]["id"] == IMAGE_ID
            and manifest["image"]["digest"] == "python@" + IMAGE_ID
            and manifest["schedule"] == [list(row) for row in schedule()]
            and manifest["variations"] == {k: asdict(VARIATIONS[k]) for k in FACTORS}
            and manifest["fixture_sha256"] == SOURCE_HASH
            and manifest["baseline"] == BASELINE and manifest["controls"] == docker.CONTROLS
            and manifest["configs"] == {m: configuration(m) for m in MODES}
            and manifest["expected"] == {m: {f: expected(m, f) for f in FACTORS} for m in MODES})
    allowed = {"manifest.json", *(key + ".json" for key, _, _ in schedule())}
    require(all(p.name in allowed for p in directory.glob("*.json")))
    runs, groups, seen = {}, [], set()
    for key, mode, factors in schedule():
        path = directory / (key + ".json")
        if path.is_file():
            runs[key] = reduce_experiment(read_json(path), mode, factors, groups, seen)
    return {"kind": "pilot_observations", "schema_version": 1, "runs": runs}


def ratio(n, d):
    return n / d if d else None


def metrics(cells):
    counts = Counter(result for truth, result in cells)
    eligible = [(truth, result) for truth, result in cells if result in RESULTS]
    n = len(eligible)
    tp = sum(a != "unchanged" and b != "unchanged" for a, b in eligible)
    fp = sum(a == "unchanged" and b != "unchanged" for a, b in eligible)
    fn = sum(a != "unchanged" and b == "unchanged" for a, b in eligible)
    tn = n - tp - fp - fn
    return {
        "planned": len(cells), "eligible": n,
        "excluded": {key: counts[key] for key in EXCLUDED},
        "outcomes": {key: counts[key] for key in RESULTS},
        "successful": counts["unchanged"] + counts["changed_output"],
        "exact_matches": sum(a == b for a, b in eligible),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "detection_fraction": ratio(tp + fp, n), "precision": ratio(tp, tp + fp),
        "recall": ratio(tp, tp + fn), "false_positive_rate": ratio(fp, fp + tn),
    }


def summarize(observations):
    require(version_one(observations, "pilot_observations"))
    runs = observations.get("runs")
    require(isinstance(runs, dict) and set(runs) <= {key for key, _, _ in schedule()})
    for run in runs.values():
        require(isinstance(run, dict) and set(run) <= set(FACTORS))
        baseline = None
        groups = {}
        for factor, row in run.items():
            require(isinstance(row, dict) and row.get("result") in RESULTS + EXCLUDED)
            result = row["result"]
            if result in RESULTS:
                require(factor != "python-version")
                require(all(type(row.get(k)) is int and row[k] > 0
                            for k in ("baseline_group", "trial_group")))
                require((row["baseline_group"] == row["trial_group"]) == (result == "unchanged"))
                require(row.get("overhead_ms") is None or valid_time(row["overhead_ms"]))
                if baseline is None:
                    baseline = row["baseline_group"]
                require(row["baseline_group"] == baseline)
                require(groups.setdefault(row["trial_group"], result) == result)
            else:
                require(result != "unscored" or factor == "python-version")
                require(not {"baseline_group", "trial_group", "overhead_ms"} & row.keys())
    slots, timings, cells = Counter(), [], {}
    for mode in MODES:
        for factor in FACTORS:
            pair = [runs.get(f"{i}-{mode}", {}).get(factor, {"result": "missing"}) for i in (1, 2)]
            for row in pair:
                slots[row["result"]] += 1
            reason = next((r for r in EXCLUDED if any(x["result"] == r for x in pair)), None)
            truth = expected(mode, factor)
            if reason:
                result = reason
            elif truth is None:
                result = "unscored"
            elif any(pair[0][key] != pair[1][key] for key in ("result", "baseline_group", "trial_group")):
                result = "unstable"
            else:
                result = pair[0]["result"]
                timings.extend(row["overhead_ms"] for row in pair if row.get("overhead_ms") is not None)
            cells[mode, factor] = (truth, result)
    return {
        "kind": "pilot_summary", "schema_version": 1, "experiments": len(runs),
        "planned_experiments": len(list(schedule())), "scheduled_slots": sum(slots.values()),
        "slots": {key: slots[key] for key in RESULTS + EXCLUDED},
        "overall": metrics(list(cells.values())),
        "by_factor": {f: metrics([cells[m, f] for m in MODES]) for f in FACTORS},
        "by_mode": {m: metrics([cells[m, f] for f in FACTORS]) for m in MODES},
        "overhead_ms": {"n": len(timings), "min": min(timings, default=None),
                        "median": statistics.median(timings) if timings else None,
                        "max": max(timings, default=None)},
    }
