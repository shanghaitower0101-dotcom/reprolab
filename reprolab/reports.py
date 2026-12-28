"""Build a shareable projection of a saved v1 record without rerunning it."""

import base64
import hashlib
import json
import math
import re
from pathlib import Path

from .experiments import assessment, compare
from .records import consistent_exit, stage_outcome, unique_object, valid_result


SECRET = re.compile(
    r"""(?ix)(\b(?:authorization|bearer|password|passwd|secret|token|api[_-]?key|"""
    r"""[a-z0-9_-]+[_-](?:password|secret|token|key))\b["']?\s*[:=]?\s*).*"""
)


def clean(value):
    if not isinstance(value, str) or not value:
        return None
    return SECRET.sub(r"\1[redacted]", value.encode("utf-8", "replace").decode())


def number(value):
    if type(value) in (float, int) and 0 <= value < math.inf:
        return value
    return None


def items(value):
    if not isinstance(value, list):
        raise ValueError("expected a list in the source record")
    return value


def obj(value):
    if not isinstance(value, dict):
        raise ValueError("expected an object in the source record")
    return value


def redact(text, secrets):
    # Locate credentials before touching their labels. Merge overlapping matches
    # against the original text so one replacement cannot expose another value.
    mask = bytearray(len(text))
    for match in SECRET.finditer(text):
        start, end = match.end(1), match.end()
        mask[start:end] = b"1" * (end - start)
    for secret in secrets:
        if not secret or secret not in text:
            continue
        pattern = re.escape(secret)
        if len(secret) < 4:
            pattern = rf"(?<!\w){pattern}(?!\w)"
        for match in re.finditer(f"(?={pattern})", text):
            start = match.start()
            mask[start:start + len(secret)] = b"1" * len(secret)
    parts = []
    offset = 0
    for match in re.finditer(b"1+", mask):
        parts.extend((text[offset:match.start()], "[redacted]"))
        offset = match.end()
    parts.append(text[offset:])
    return "".join(parts)


def stream(encoded, preview, secrets, capture_truncated=False):
    if encoded is None:
        return None
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError):
        return {"error": "Invalid Base64"}
    result = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
              "capture_truncated": capture_truncated}
    # A cut through an override value would prevent exact secret matching.
    if preview and data and not capture_truncated:
        text = data.decode("utf-8", errors="backslashreplace")
        text = redact(text, secrets)
        result.update(preview=text[:2000], truncated=len(text) > 2000)
    return result


def stage(data, ref, preview):
    data = obj(data)
    status = clean(data.get("status")) or "unknown"
    code = data.get("exit_code")
    code = code if type(code) is int else None
    outcome = status
    if status == "skipped" and data.get("exit_code") is not None:
        outcome = "inconclusive"
    elif status in ("completed", "timeout", "launch_error") and not consistent_exit(data):
        outcome = "inconclusive"
    elif status == "completed":
        outcome = "inconclusive" if code is None else ("success" if code == 0 else "failed")
    if any(k in data for k in ("max_output_bytes", "stdout_truncated", "stderr_truncated")):
        if not valid_result(data, complete=False):
            outcome = "inconclusive"
            preview = False
    overrides = obj(data.get("env_overrides", {}))
    context = obj(data.get("context", {}))
    values = list(overrides.items()) + list(obj(context.get("env", {})).items())
    secrets = {v for _, v in values if isinstance(v, str) and v}
    # Tiny credential values are indistinguishable from ordinary substrings.
    if any(SECRET.search(key) and isinstance(v, str) and 0 < len(v) < 4 for key, v in values):
        preview = False
    return {
        "ref": ref, "status": status, "outcome": outcome, "exit_code": code,
        "duration_seconds": number(data.get("duration_seconds")),
        "timeout_seconds": number(data.get("timeout_seconds")),
        "reason": clean(data.get("reason")),
        "stdout": stream(data.get("stdout_base64"), preview, secrets, data.get("stdout_truncated") is True),
        "stderr": stream(data.get("stderr_base64"), preview, secrets, data.get("stderr_truncated") is True),
    }


def audit_summary(data, ref, preview):
    data = obj(data)
    image = obj(data.get("image", {}))
    stages = [stage(data.get(key, {}), f"{ref}.{key}".lstrip("."), preview)
              for key in ("install", "execute")]
    outcome = clean(data.get("outcome")) or "unknown"
    if outcome in ("success", "install_failed", "install_timeout", "execute_failed", "execute_timeout"):
        install = stage_outcome("install", data.get("install", {}))
        expected = (stage_outcome("execute", data.get("execute", {}))
                    if install == "success" else install)
        if (expected != outcome or any(s["outcome"] == "inconclusive" for s in stages)
                or ("project" in data and data.get("transfer_verified") is not True)
                or (install != "success" and stages[1]["status"] != "skipped")
                or obj(data.get("cleanup", {})).get("status") == "failed"):
            outcome = "inconclusive"
    return {
        "ref": ref, "outcome": outcome,
        "transfer_verified": data.get("transfer_verified") is True if "project" in data else None,
        "cleanup": clean(obj(data.get("cleanup", {})).get("status")),
        "image_id": clean(image.get("id")), "digest": clean(image.get("digest")),
        "stages": stages,
    }


def has_evidence(record, ref):
    if not re.fullmatch(r"\w+(?:\[\d+\]|\.\w+)*", ref):
        return False
    node = record
    for part in ref.replace("[", ".").replace("]", "").split("."):
        if isinstance(node, dict):
            if part not in node:
                return False
            node = node[part]
        elif isinstance(node, list) and part.isdecimal() and len(part) < 10 and int(part) < len(node):
            node = node[int(part)]
        else:
            return False
    return True


def finding(data, record):
    result = {key: clean(data.get(key)) for key in (
        "rule_id", "status", "trial", "observation", "hypothesis", "suggestion"
    )}
    result["evidence"] = [clean(ref) for ref in items(data.get("evidence", [])) if clean(ref)]
    if not result["evidence"] or not all(has_evidence(record, ref) for ref in result["evidence"]):
        result["status"] = "inconclusive"
    return result


def build_report(path: Path, preview: bool = False) -> dict:
    raw = path.read_bytes()
    data = obj(json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object))
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("expected a version 1 source record")
    kind = data.get("kind", "baseline")
    runs = []
    trials = []
    unreliable = set()
    trial_results = {}
    baseline_check = clean(obj(data.get("baseline_check") or {}).get("finding"))
    outcome = clean(data.get("outcome")) or "unknown"
    if kind == "baseline" and "status" in data:
        local = stage(data, "$", preview)
        outcome = local["outcome"]
        runs.append({"ref": "$", "outcome": outcome, "stages": [local]})
    elif kind == "audit":
        runs.append(audit_summary(data, "", preview))
        outcome = runs[0]["outcome"]
    elif kind == "experiment":
        for key in ("baseline", "baseline_repeat"):
            if data.get(key) is not None:
                runs.append(audit_summary(data[key], key, preview))
        base, repeat = data.get("baseline"), data.get("baseline_repeat")
        if baseline_check == "unchanged" and (
            len(runs) != 2 or any(r["outcome"] != "success" for r in runs)
            or data.get("project") != base.get("project")
            or compare(base, repeat)["finding"] != "unchanged"
        ):
            baseline_check = "inconclusive"
        for index, entry in enumerate(items(data.get("trials", []))):
            trial = obj(entry)
            ref = f"trials[{index}]"
            trial_result = clean(trial.get("finding")) or "inconclusive"
            if trial.get("audit") is not None:
                audit = trial["audit"]
                runs.append(audit_summary(audit, ref + ".audit", preview))
                if trial_result in ("unchanged", "execution_failure", "timeout", "changed_output"):
                    if (baseline_check != "unchanged" or runs[-1]["outcome"] == "inconclusive"
                            or compare(base, audit)["finding"] != trial_result):
                        trial_result = "inconclusive"
            elif trial_result != "skipped":
                trial_result = "inconclusive"
            if trial_result == "inconclusive":
                unreliable.add(ref)
            trial_results[ref] = trial_result
            trials.append({
                "ref": ref, "id": clean(trial.get("id")), "factor": clean(trial.get("factor")),
                "finding": trial_result, "reason": clean(trial.get("reason")),
                "changed_fields": [clean(f) for f in items(trial.get("changed_fields", []))],
            })
            if "project" in data:
                prediction = clean(trial.get("expected"))
                trials[-1].update(expected=prediction, assessment=assessment(prediction, trial_result))
    else:
        raise ValueError("expected a baseline, audit or experiment record")

    analysis = obj(data.get("analysis", {}))
    hints = [obj(h) for h in items(analysis.get("hints", []))]
    if analysis.get("error"):
        hints.append(obj(analysis["error"]))
    diagnostics = [finding(obj(d), data) for d in items(data.get("diagnostics", []))]
    expected = {"EXP003": "execution_failure", "EXP004": "timeout", "EXP005": "changed_output",
                "EXP006": "unchanged"}
    for item in diagnostics:
        refs = {path.split(".")[0] for path in item["evidence"]}
        rule = item["rule_id"]
        if (outcome == "inconclusive" or baseline_check == "inconclusive" or refs & unreliable
                or (rule in expected and not any(trial_results.get(r) == expected[rule] for r in refs))
                or (rule == "RUN001" and outcome not in ("install_failed", "execute_failed"))
                or (rule == "RUN002" and outcome not in ("install_timeout", "execute_timeout"))):
            item["status"] = "inconclusive"
            item["hypothesis"] = None
    report = {
        "kind": "report", "schema_version": 1, "source_kind": kind,
        "source_sha256": hashlib.sha256(raw).hexdigest(), "outcome": outcome,
        "output_previews": preview, "runs": runs, "trials": trials,
        "baseline_check": baseline_check,
        "diagnostics": diagnostics,
        "guidance": [
            {"rule_id": clean(h.get("rule_id")), "line": number(h.get("line")), "source": clean(h.get("source")),
             "trial": clean(h.get("trial")), "observation": clean(h.get("observation")),
             "suggestion": clean(h.get("suggestion"))} for h in hints
        ],
    }
    if "project" in data:
        project = obj(data["project"])
        report["project"] = {k: clean(project.get(k)) for k in (
            "name", "version", "provenance", "source_sha256", "config_sha256"
        )}
        report["project"]["limitations"] = [clean(v) for v in items(project.get("limitations", []))]
    return report
