"""Evidence comparisons and orchestration without launching Docker."""

import base64
import copy
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reprolab.experiments import VARIATIONS, compare, experiment


CONFIG = Path("fixtures/sensitive.json")


def sample():
    stage = {"exit_code": 0, "status": "completed", "stdout_base64": "",
             "stderr_base64": "", "error": None, "duration_seconds": 0.05}
    return {"image": {"id": "fixed"}, "fixture_sha256": "fixture", "isolation": {"NetworkMode": "none"},
            "container_runtime": {"alternate_python": [], "python": "3.12.16"}, "outcome": "success",
            "cleanup": {"status": "absent"},
            "install": stage.copy(), "execute": stage.copy()}


class ComparisonTests(unittest.TestCase):
    def test_incomplete_evidence_cannot_match_or_establish_a_difference(self):
        for key in ("cleanup", "fixture_sha256", "image", "isolation", "container_runtime"):
            run = sample()
            del run[key]
            self.assertEqual(compare(run, run)["finding"], "inconclusive")
        for bad in ({"stdout_base64": "!"}, {"exit_code": False},
                    {"status": "timeout"}, {"duration_seconds": -1},
                    {"stdout_truncated": True, "max_output_bytes": 0, "stderr_truncated": False}):
            run = sample()
            run["execute"].update(bad)
            with self.subTest(bad=bad):
                self.assertEqual(compare(run, run)["finding"], "inconclusive")
                self.assertEqual(compare(sample(), run)["finding"], "inconclusive")
        for key in ("stdout_base64", "exit_code", "error", "status", "duration_seconds"):
            run = sample()
            del run["install"][key]
            with self.subTest(key=key):
                self.assertEqual(compare(run, run)["finding"], "inconclusive")

    @patch("reprolab.experiments.run_audit")
    def test_repeated_prefix_does_not_establish_stability(self, run):
        data = sample()
        data["execute"].update(max_output_bytes=0, stderr_truncated=True, stdout_truncated=False)
        run.return_value = data
        record = experiment(CONFIG, ["cwd"])
        self.assertEqual(record["outcome"], "unstable_baseline")
        self.assertEqual(record["diagnostics"][0]["status"], "inconclusive")
        self.assertEqual(run.call_count, 2)

    def test_ignores_duration_but_preserves_binary_differences(self):
        baseline = sample()
        trial = sample()
        trial["install"]["duration_seconds"] = 9
        trial["execute"]["duration_seconds"] = 3
        self.assertEqual(compare(baseline, trial)["finding"], "unchanged")
        baseline["execute"]["stderr_base64"] = base64.b64encode(b"\xff").decode()
        trial["execute"]["stderr_base64"] = base64.b64encode(b"\xfe").decode()
        self.assertEqual(compare(baseline, trial), {
            "finding": "changed_output", "changed_fields": ["execute.stderr_base64"],
        })

    def test_environment_or_install_drift_is_inconclusive(self):
        for field in ("image", "fixture_sha256", "container_runtime", "isolation"):
            with self.subTest(field=field):
                result = compare(sample(), sample() | {field: "changed"})
                self.assertEqual(result["finding"], "inconclusive")
        trial = sample()
        trial["install"]["stdout_base64"] = "Cg=="
        self.assertEqual(compare(sample(), trial)["finding"], "inconclusive")
        trial["outcome"] = "install_timeout"
        trial["install"].update(status="timeout", exit_code=None)
        trial["execute"] = {"status": "skipped"}
        self.assertEqual(compare(sample(), trial)["finding"], "inconclusive")

    def test_interruption_and_docker_failures_are_not_target_failures(self):
        for outcome, expected in (("infrastructure_error", "infrastructure_failure"),
                                  ("cleanup_failed", "infrastructure_failure"),
                                  ("interrupted", "inconclusive")):
            with self.subTest(outcome=outcome):
                trial = sample() | {"outcome": outcome, "isolation": None}
                self.assertEqual(compare(sample(), trial)["finding"], expected)

    @patch("reprolab.experiments.run_audit")
    def test_failed_baseline_stops_before_trials(self, run):
        run.return_value = sample() | {"outcome": "install_failed"}
        record = experiment(CONFIG)
        self.assertEqual(record["outcome"], "failed_baseline")
        self.assertEqual(run.call_count, 1)
        self.assertEqual(len(record["trials"]), len(VARIATIONS))
        self.assertTrue(all(t["reason"] == "failed_baseline" for t in record["trials"]))

    @patch("reprolab.experiments.run_audit")
    def test_unstable_repeat_blocks_comparison(self, run):
        repeated = sample()
        repeated["execute"]["stdout_base64"] = "Cg=="
        run.side_effect = [sample(), repeated]
        record = experiment(CONFIG, ["env"])
        self.assertEqual(record["outcome"], "unstable_baseline")
        self.assertEqual(record["baseline_check"]["changed_fields"], ["execute.stdout_base64"])
        self.assertIsNone(record["trials"][0]["audit"])

    @patch("reprolab.experiments.run_audit")
    def test_cleanup_failure_stops_remaining_trials(self, run):
        run.side_effect = [sample(), sample(), sample() | {"outcome": "cleanup_failed"}]
        record = experiment(CONFIG, ["env", "cwd"])
        self.assertEqual(record["outcome"], "cleanup_failed")
        self.assertEqual(record["trials"][0]["finding"], "infrastructure_failure")
        self.assertEqual(record["trials"][1]["reason"], "cleanup_failed")

    @patch("reprolab.experiments.run_audit")
    def test_version_selection_when_another_minor_is_available(self, run):
        baseline = sample()
        baseline["container_runtime"]["alternate_python"] = ["/usr/bin/python3.11"]
        run.side_effect = [baseline, copy.deepcopy(baseline), copy.deepcopy(baseline)]
        record = experiment(CONFIG, ["python-version"])
        self.assertEqual(record["trials"][0]["modified"], "/usr/bin/python3.11")
        self.assertEqual(run.call_args.kwargs["context"]["interpreter"], "/usr/bin/python3.11")
        self.assertEqual(run.call_args.kwargs["image"], baseline["image"])

    def test_invalid_selection_and_existing_record(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "record.json"
            for options in (["--only", "unknown"], []):
                if not options:
                    path.write_text("keep")
                result = subprocess.run(
                    [sys.executable, "-m", "reprolab", "experiment", CONFIG,
                     "--record", path, *options], capture_output=True, timeout=10,
                )
                self.assertEqual(result.returncode, 2)
            self.assertEqual(path.read_text(), "keep")
