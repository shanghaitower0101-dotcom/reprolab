"""Build a shareable projection of a saved v1 record without rerunning it."""

import base64
import hashlib
import json
import math
import re
from pathlib import Path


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


def stream(encoded, preview, secrets):
    if encoded is None:
        return None
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError):
        return {"error": "Invalid Base64"}
    result = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if preview and data:
        text = data.decode("utf-8", errors="backslashreplace")
        for secret in secrets:
            text = text.replace(secret, "[redacted]")
        text = clean(text)
        result.update(preview=text[:2000], truncated=len(text) > 2000)
    return result


def stage(data, ref, preview):
    data = obj(data)
    status = clean(data.get("status")) or "unknown"
    code = data.get("exit_code")
    code = code if type(code) is int else None
    outcome = status
    if status == "completed":
        outcome = "inconclusive" if code is None else ("success" if code == 0 else "failed")
    overrides = obj(data.get("env_overrides", {}))
    context = obj(data.get("context", {}))
    values = {**overrides, **obj(context.get("env", {}))}
    secrets = sorted({v for v in values.values() if isinstance(v, str) and v},
                     key=lambda v: (-len(v), v))
    return {
        "ref": ref, "status": status, "outcome": outcome, "exit_code": code,
        "duration_seconds": number(data.get("duration_seconds")),
        "timeout_seconds": number(data.get("timeout_seconds")),
        "reason": clean(data.get("reason")),
        "stdout": stream(data.get("stdout_base64"), preview, secrets),
        "stderr": stream(data.get("stderr_base64"), preview, secrets),
    }


def audit_summary(data, ref, preview):
    data = obj(data)
    image = obj(data.get("image", {}))
    return {
        "ref": ref, "outcome": clean(data.get("outcome")) or "unknown",
        "cleanup": clean(obj(data.get("cleanup", {})).get("status")),
        "image_id": clean(image.get("id")), "digest": clean(image.get("digest")),
        "stages": [stage(data.get(key, {}), f"{ref}.{key}".lstrip("."), preview)
                   for key in ("install", "execute")],
    }


def has_evidence(record, ref):
    if not re.fullmatch(r"\w+(?:\[\d+\]|\.\w+)*", ref):
        return False
    node = record
    for part in ref.replace("[", ".").replace("]", "").split("."):
        if isinstance(node, dict):
            node = node.get(part)
        elif isinstance(node, list) and part.isdecimal() and len(part) < 10 and int(part) < len(node):
            node = node[int(part)]
        else:
            return False
    return node is not None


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
    data = obj(json.loads(raw.decode("utf-8")))
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ValueError("expected a version 1 source record")
    kind = data.get("kind", "baseline")
    runs = []
    trials = []
    outcome = clean(data.get("outcome")) or "unknown"
    if kind == "baseline" and "status" in data:
        local = stage(data, "$", preview)
        outcome = local["outcome"]
        runs.append({"ref": "$", "outcome": outcome, "stages": [local]})
    elif kind == "audit":
        runs.append(audit_summary(data, "", preview))
    elif kind == "experiment":
        for key in ("baseline", "baseline_repeat"):
            if data.get(key) is not None:
                runs.append(audit_summary(data[key], key, preview))
        for index, entry in enumerate(items(data.get("trials", []))):
            trial = obj(entry)
            ref = f"trials[{index}]"
            trial_result = clean(trial.get("finding")) or "inconclusive"
            if trial.get("audit") is not None:
                runs.append(audit_summary(trial["audit"], ref + ".audit", preview))
            elif trial_result != "skipped":
                trial_result = "inconclusive"
            trials.append({
                "ref": ref, "id": clean(trial.get("id")), "factor": clean(trial.get("factor")),
                "finding": trial_result, "reason": clean(trial.get("reason")),
                "changed_fields": [clean(f) for f in items(trial.get("changed_fields", []))],
            })
    else:
        raise ValueError("expected a baseline, audit or experiment record")

    analysis = obj(data.get("analysis", {}))
    hints = [obj(h) for h in items(analysis.get("hints", []))]
    if analysis.get("error"):
        hints.append(obj(analysis["error"]))
    return {
        "kind": "report", "schema_version": 1, "source_kind": kind,
        "source_sha256": hashlib.sha256(raw).hexdigest(), "outcome": outcome,
        "output_previews": preview, "runs": runs, "trials": trials,
        "baseline_check": clean(obj(data.get("baseline_check") or {}).get("finding")),
        "diagnostics": [finding(obj(d), data) for d in items(data.get("diagnostics", []))],
        "guidance": [
            {"rule_id": clean(h.get("rule_id")), "line": number(h.get("line")),
             "trial": clean(h.get("trial")), "observation": clean(h.get("observation")),
             "suggestion": clean(h.get("suggestion"))} for h in hints
        ],
    }
