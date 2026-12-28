"""End-to-end AssumptionBreaker tests with the approved local Docker image."""

import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(os.environ.get("REPROLAB_DOCKER_TESTS") == "1",
                     "set REPROLAB_DOCKER_TESTS=1 for real Docker experiments")
class ExperimentIntegration(unittest.TestCase):
    def perform(self, fixture, *selection, code=0, **changes):
        with tempfile.TemporaryDirectory() as directory:
            spec = json.loads(Path(f"fixtures/{fixture}.json").read_text())
            path = Path(directory) / "config.json"
            path.write_text(json.dumps(spec | changes))
            output = Path(directory) / "evidence.json"
            args = [arg for key in selection for arg in ("--only", key)]
            result = subprocess.run(
                [sys.executable, "-m", "reprolab", "experiment", path, "--record", output, *args],
                text=True, capture_output=True, timeout=180,
                env={**os.environ, "REPROLAB_PRIVATE_TEST": "not-for-records"},
            )
            self.assertEqual(result.returncode, code, (result.stdout, result.stderr))
            raw = output.read_text()
            self.assertNotIn("not-for-records", raw)
            record = json.loads(raw)
            if any(t["finding"] == "timeout" for t in record["trials"]):
                machine, page = Path(directory) / "report.json", Path(directory) / "report.html"
                subprocess.run([sys.executable, "-m", "reprolab", "report", output,
                                "--json", machine, "--html", page], check=True, capture_output=True)
                findings = json.loads(machine.read_text())["diagnostics"]
                self.assertIn(("EXP004", "observed"), [(d["rule_id"], d["status"]) for d in findings])
                self.assertIn("EXP004 · observed", page.read_text())
        self.assertEqual(record["kind"], "experiment")
        self.assertEqual(record["schema_version"], 1)
        self.assertIn(record["outcome"], result.stdout)
        runs = [record["baseline"], record["baseline_repeat"]]
        runs.extend(item["audit"] for item in record["trials"])
        runs = [run for run in runs if run]
        self.assertEqual(len({run["container_id"] for run in runs}), len(runs))
        remaining = subprocess.check_output(
            ["docker", "ps", "-a", "--no-trunc", "-q", "--filter", "label=reprolab.audit"],
            text=True, timeout=15,
        ).splitlines()
        for run in runs:
            self.assertNotIn(run["container_id"], remaining)
            self.assertEqual(run["cleanup"]["status"], "absent")
            self.assertEqual(run["image"], runs[0]["image"])
            self.assertEqual(run["isolation"], runs[0]["isolation"])
        for item in record["trials"]:
            self.assertIn(item["id"], result.stdout)
            if item["audit"]:
                original = runs[0]["execute"]["context"]
                changed = item["audit"]["execute"]["context"]
                before = original | original["env"]
                after = changed | changed["env"]
                differences = {k for k in before if k != "env" and before[k] != after[k]}
                self.assertEqual(differences, {item["factor"]})
                self.assertEqual(before[item["factor"]], item["baseline_value"])
                self.assertEqual(after[item["factor"]], item["modified"])
        return record

    def test_sensitive_fixture(self):
        record = self.perform("sensitive")
        findings = {f["trial"]: f for f in record["diagnostics"]}
        self.assertEqual(findings["cwd"]["rule_id"], "EXP003")
        self.assertIn("hypothesis", findings["unset"])
        self.assertEqual(findings["env"]["rule_id"], "EXP005")
        self.assertIn("baseline.execute", findings["cwd"]["evidence"])
        self.assertEqual(record["baseline_check"]["finding"], "unchanged")
        trials = {trial["id"]: trial for trial in record["trials"]}
        for key, evidence in (("cwd", b"FileNotFoundError"), ("unset", b"KeyError"),
                              ("permissions", b"PermissionError")):
            item = trials[key]
            self.assertEqual(item["finding"], "execution_failure")
            stage = item["audit"]["execute"]
            self.assertNotEqual(stage["exit_code"], 0)
            self.assertIn(evidence, base64.b64decode(stage["stderr_base64"]))
        baseline = base64.b64decode(record["baseline"]["execute"]["stdout_base64"])
        for key, evidence in (("env", b"green"), ("path", "sample café.txt".encode()),
                              ("timezone", b"09:00"), ("hash-seed", None)):
            item = trials[key]
            self.assertEqual(item["finding"], "changed_output")
            actual = base64.b64decode(item["audit"]["execute"]["stdout_base64"])
            if evidence:
                self.assertIn(evidence, actual)
                self.assertNotIn(evidence, baseline)
            else:
                self.assertNotEqual(actual.split()[-1], baseline.split()[-1])
        if not record["baseline"]["container_runtime"]["alternate_python"]:
            self.assertEqual(trials["python-version"]["finding"], "skipped")
            self.assertIn("second Python", trials["python-version"]["reason"])

    def test_negative_control(self):
        record = self.perform("robust")
        self.assertTrue(record["analysis"]["hints"])
        self.assertFalse(any(f["status"] == "observed" for f in record["diagnostics"]))
        self.assertEqual(record["outcome"], "completed")
        for item in record["trials"]:
            if item["id"] != "python-version" or item["audit"]:
                self.assertEqual(item["finding"], "unchanged", item["id"])

    def test_selected_timeout_then_independent_trial(self):
        record = self.perform("sensitive", "unset", "env",
                              execute=["python", "/tmp/fixture.py", "wait"], execute_timeout=1)
        self.assertEqual(record["selected"], ["unset", "env"])
        self.assertEqual(record["diagnostics"][0]["rule_id"], "EXP004")
        self.assertEqual([t["finding"] for t in record["trials"]], ["timeout", "unchanged"])

    def test_failed_install(self):
        record = self.perform("install-failure", "cwd", code=1)
        self.assertEqual(record["baseline"]["install"]["exit_code"], 7)
        self.assertEqual(record["trials"][0]["reason"], "failed_baseline")
        self.assertIsNone(record["baseline_repeat"])
