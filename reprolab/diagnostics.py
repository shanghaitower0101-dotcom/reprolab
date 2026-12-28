"""Explain observed outcomes separately from possible causes."""

from .records import valid_result


def audit_findings(record: dict) -> list[dict]:
    outcome = record["outcome"]
    if outcome == "success":
        return []
    if outcome in {"interrupted", "infrastructure_error", "cleanup_failed"}:
        return [{"rule_id": "RUN003", "status": "inconclusive",
                 "observation": f"Audit ended with {outcome}.",
                 "evidence": ["outcome", "error", "cleanup"],
                 "suggestion": "Check Docker availability and container cleanup before retrying."}]
    step = "install" if outcome.startswith("install_") else "execute"
    data = record[step]
    timed_out = data["status"] == "timeout"
    return [{
        "rule_id": "RUN002" if timed_out else "RUN001", "status": "observed",
        "observation": f"{step} ended with {data['status']} and exit code {data['exit_code']}.",
        "evidence": [step, "outcome"],
        "suggestion": ("Review partial output and the configured deadline." if timed_out else
                       "Check the stage command, launch error and captured stderr."),
    }]


def experiment_findings(record: dict) -> list[dict]:
    check = record.get("baseline_check") or {}
    baseline = record["baseline"]
    repeat = record.get("baseline_repeat")
    if (baseline["outcome"] != "success" or not repeat or repeat["outcome"] != "success"
            or check.get("finding") != "unchanged"):
        return [{"rule_id": "EXP001", "status": "inconclusive",
                 "observation": "Two successful matching baselines were not established.",
                 "evidence": ["baseline", "baseline_repeat", "baseline_check"],
                 "suggestion": "Resolve baseline errors or varying output before comparing trials."}]

    findings = []
    for index, trial in enumerate(record["trials"]):
        result = trial["finding"]
        if result == "unchanged" and trial.get("assessment") == "review_needed":
            findings.append({"rule_id": "EXP006", "status": "observed", "trial": trial["id"],
                             "observation": "The comparison was unchanged despite a predicted difference.",
                             "evidence": ["baseline.execute", "baseline_check", f"trials[{index}]"],
                             "suggestion": "Check the prediction and whether the input exercised this factor."})
        if result == "unchanged":
            continue
        ref = f"trials[{index}]"
        evidence = ["baseline.execute", "baseline_check", ref]
        run = trial.get("audit")
        expected = {"execution_failure": "execute_failed", "timeout": "execute_timeout",
                    "changed_output": "success"}
        if (not run or result not in expected or run.get("outcome") != expected[result]
                or any(not valid_result(audit.get(stage))
                       for audit in (baseline, repeat, run) for stage in ("install", "execute"))
                or run.get("install", {}).get("exit_code") != 0
                or not run.get("execute", {}).get("status")
                or not trial.get("changed_fields")):
            findings.append({
                "rule_id": "EXP002", "status": "inconclusive", "trial": trial["id"],
                "observation": trial.get("reason") or f"Comparison returned {result}.",
                "evidence": evidence,
                "suggestion": "Check trial availability, setup and cleanup before repeating.",
            })
            continue
        rule, advice = {
            "execution_failure": ("EXP003", "Inspect the trial error and repeat the same change."),
            "timeout": ("EXP004", "Check partial output and repeat with a consistent deadline."),
            "changed_output": ("EXP005", "Compare the streams against expected output."),
        }[result]
        item = {
            "rule_id": rule, "status": "observed", "trial": trial["id"],
            "observation": f"{trial['factor']} trial returned {result}.",
            "evidence": evidence + [f"{ref}.audit.{field}" for field in trial["changed_fields"]],
            "suggestion": advice,
        }
        if result == "execution_failure" and trial["id"] == "cwd":
            item["hypothesis"] = "A file lookup or the command itself may depend on the launch directory."
            item["suggestion"] = "Check stderr and resolve resources against an explicit base directory."
        if result == "execution_failure" and trial["id"] == "unset":
            item["hypothesis"] = "The program may require the removed environment variable."
            item["suggestion"] = "Check the missing key in stderr and document or validate required settings."
        if trial.get("assessment") == "as_expected":
            item.pop("hypothesis", None)
            item["suggestion"] = "This matches the declared expectation. Confirm against the documented behavior."
        elif trial.get("assessment") == "review_needed":
            item["suggestion"] += " Review the mismatch against the declared expectation."
        findings.append(item)
    return findings
