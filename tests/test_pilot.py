import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from reprolab import pilot
from reprolab.__main__ import main
from reprolab.pilot_stats import extract, read_json, reduce_experiment, summarize


def dataset():
    return {"kind": "pilot_observations", "schema_version": 1, "runs": {}}


def pair(data, mode, factor, result):
    for index in (1, 2):
        run = data["runs"].setdefault(f"{index}-{mode}", {})
        if result == "skipped":
            run[factor] = {"result": result}
            continue
        run[factor] = {"result": result, "baseline_group": 1,
                       "trial_group": 1 if result == "unchanged" else 2,
                       "overhead_ms": 10 * index}


class PilotStatistics(unittest.TestCase):
    def test_cross_factor_baseline_and_invalid_exclusions(self):
        data = read_json(Path("docs/pilot-observations.json"))
        for key in ("1-sensitive", "2-sensitive"):
            data["runs"][key]["cwd"]["baseline_group"] = 99
        with self.assertRaises(ValueError):
            summarize(data)
        data = read_json(Path("docs/pilot-observations.json"))
        run = data["runs"]["1-sensitive"]
        run["env"]["trial_group"] = run["cwd"]["trial_group"]
        with self.assertRaises(ValueError):
            summarize(data)
        for row in (None, {}, {"result": "skipped", "overhead_ms": 5},
                    {"result": "unchanged"}, {"result": "unscored"}):
            bad = dataset()
            bad["runs"]["1-robust"] = {"cwd": row}
            with self.subTest(row=row), self.assertRaises(ValueError):
                summarize(bad)

    def test_ordered_trials_allow_gaps_only(self):
        record = dict(kind="experiment", schema_version=1, selected=["cwd", "unset", "env"],
                      trials=[{"id": "env"}, {"id": "cwd"}])
        with self.assertRaises(ValueError):
            reduce_experiment(record, "robust", record["selected"], [], set())
        record["trials"].reverse()
        rows = reduce_experiment(record, "robust", record["selected"], [], set())
        self.assertEqual(rows["unset"]["result"], "missing")

    def test_mixed_ground_truth(self):
        data = dataset()
        pair(data, "sensitive", "cwd", "execution_failure")  # TP
        pair(data, "sensitive", "env", "unchanged")          # FN
        pair(data, "robust", "cwd", "timeout")              # FP
        pair(data, "robust", "env", "unchanged")            # TN
        pair(data, "wait", "unset", "changed_output")       # TP, wrong category
        pair(data, "sensitive", "python-version", "skipped")
        stats = summarize(data)
        total = stats["overall"]
        self.assertEqual(total["eligible"], 5)
        self.assertEqual(total["exact_matches"], 2)
        self.assertEqual(total["successful"], 3)
        self.assertEqual(total["precision"], 2/3)
        self.assertEqual(total["recall"], 2/3)
        self.assertEqual(total["false_positive_rate"], 1/2)
        self.assertEqual(total["detection_fraction"], 3/5)
        self.assertEqual(stats["by_factor"]["env"]["recall"], 0)
        self.assertIsNone(stats["by_factor"]["env"]["precision"])
        self.assertEqual(stats["overhead_ms"], {"n": 10, "median": 15, "min": 10, "max": 20})
        self.assertEqual(stats["slots"]["skipped"], 2)
        self.assertEqual(total["excluded"]["skipped"], 1)

    def test_disagreement_and_missing_pass(self):
        data = dataset()
        pair(data, "wait", "unset", "timeout")
        pair(data, "sensitive", "cwd", "execution_failure")
        pair(data, "robust", "permissions", "unchanged")
        data["runs"]["1-wait"]["unset"]["trial_group"] = 3
        data["runs"]["2-sensitive"]["cwd"]["result"] = "changed_output"
        del data["runs"]["2-robust"]
        stats = summarize(data)
        self.assertEqual(stats["overall"]["eligible"], 0)
        self.assertEqual(stats["overall"]["excluded"]["unstable"], 2)
        self.assertEqual(stats["overall"]["excluded"]["missing"], 22)
        self.assertIsNone(stats["overall"]["precision"])
        self.assertIsNone(stats["overall"]["recall"])
        self.assertIsNone(stats["overhead_ms"]["median"])

    def test_unknown_timings_and_private_fields(self):
        data = dataset()
        pair(data, "robust", "env", "unchanged")
        trial = data["runs"]["1-robust"]["env"]
        trial.update(overhead_ms=None, stderr="private-string")
        stats = summarize(data)
        self.assertEqual(stats["overhead_ms"]["n"], 1)
        self.assertNotIn("private-string", json.dumps(stats))
        self.assertEqual(stats["overall"]["tn"], 1)

    def test_unsupported_and_invalid_values(self):
        for key, value in (("result", "guess"), ("baseline_group", False),
                           ("overhead_ms", float("nan")), ("overhead_ms", -10)):
            data = dataset()
            pair(data, "sensitive", "env", "changed_output")
            data["runs"]["1-sensitive"]["env"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                summarize(data)

    def test_published_counts_reproduce_offline(self):
        data = read_json(Path("docs/pilot-observations.json"))
        data["runs"] = dict(reversed(data["runs"].items()))
        self.assertEqual(summarize(data), read_json(Path("docs/pilot-summary.json")))


class PilotCollection(unittest.TestCase):
    def test_infrastructure_exit_and_retry(self):
        self.enterContext(patch.object(sys, "argv", ["reprolab", "pilot", "collect", str(self.raw)]))
        with patch.object(pilot.docker, "inspect_image", side_effect=pilot.docker.DockerError("offline")):
            self.assertEqual(main(), 125)
        self.assertFalse(self.raw.exists())
        self.run_experiment.assert_not_called()

    def test_manifest_hash_mismatch(self):
        self.run_experiment.return_value = {"outcome": "infrastructure_error"}
        pilot.collect(self.raw)
        path = self.raw / "manifest.json"
        manifest = read_json(path)
        manifest["protocol_sha256"] = "0" * 64
        path.write_text(json.dumps(manifest))
        with self.assertRaises(ValueError):
            extract(self.raw)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.raw = self.root / "raw"
        image = {"id": pilot.IMAGE_ID, "digest": "python@" + pilot.IMAGE_ID}
        self.enterContext(patch.object(pilot.docker, "inspect_image", return_value=image))
        self.run_experiment = self.enterContext(patch.object(pilot, "experiment"))

    def test_manifest_precedes_measurement_and_no_overwrite(self):
        def simulate(path, factors, **kwargs):
            plan = read_json(self.raw / "manifest.json")
            self.assertEqual(plan["expected"]["wait"]["unset"], "timeout")
            self.assertEqual(kwargs["pinned_image"], plan["image"])
            return {"outcome": "completed"}

        self.run_experiment.side_effect = simulate
        self.assertTrue(pilot.collect(self.raw))
        calls = self.run_experiment.call_args_list
        self.assertEqual([c.args[0].stem for c in calls],
                         ["sensitive", "robust", "wait", "wait", "robust", "sensitive"])
        self.assertEqual(calls[0].args[1], calls[-1].args[1][::-1])
        with self.assertRaises(FileExistsError):
            pilot.collect(self.raw)

    def test_cleanup_failure_stops_collection(self):
        self.run_experiment.return_value = {
            "kind": "experiment", "schema_version": 1, "trials": [],
            "selected": list(pilot.FACTORS), "outcome": "cleanup_failed",
            "baseline": {"outcome": "cleanup_failed"},
        }
        self.assertFalse(pilot.collect(self.raw))
        self.run_experiment.assert_called_once()
        summary = summarize(extract(self.raw))
        self.assertEqual(summary["slots"]["infrastructure_failure"], 8)
        self.assertEqual(summary["slots"]["missing"], 40)
        self.assertEqual(summary["overall"]["eligible"], 0)

    def test_duplicate_trials_and_reused_container(self):
        record = {"schema_version": 1, "kind": "experiment", "selected": ["cwd"],
                  "trials": [{"id": "cwd"}, {"id": "cwd"}]}
        with self.assertRaises(ValueError):
            reduce_experiment(record, "sensitive", ["cwd"], [], set())
        record["trials"].clear()
        record["baseline"] = {"container_id": "same", "outcome": "success"}
        record["baseline_repeat"] = deepcopy(record["baseline"])
        with self.assertRaises(ValueError):
            reduce_experiment(record, "sensitive", ["cwd"], [], set())

    def test_cli_rejects_corrupt_and_duplicate_json(self):
        source, output = self.root / "source.json", self.root / "result.json"
        for bad in ("{", "[]", '{"runs": {}, "runs": {}}', '{"kind":"pilot_observations"}'):
            source.write_text(bad)
            response = subprocess.run(
                [sys.executable, "-m", "reprolab", "pilot", "summarize", source,
                 "--output", output], capture_output=True, timeout=10,
            )
            self.assertEqual(response.returncode, 2)
            self.assertNotIn(b"Traceback", response.stderr)
            self.assertFalse(output.exists())

    def test_baseline_exclusions(self):
        record = {"kind": "experiment", "schema_version": 1, "selected": [], "trials": [],
                  "baseline": {"outcome": "install_failed"}}
        self.assertEqual(reduce_experiment(record, "wait", [], [], set())["env"]["result"],
                         "failed_baseline")
        record.update(baseline={"outcome": "success"}, baseline_repeat={"outcome": "success"},
                      baseline_check={"finding": "changed_output"})
        self.assertEqual(reduce_experiment(record, "wait", [], [], set())["env"]["result"],
                         "unstable")
