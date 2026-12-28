"""Run only the bundled, reviewed multi-file demonstration and inline probes."""

import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(os.environ.get("REPROLAB_DOCKER_TESTS") == "1",
                     "set REPROLAB_DOCKER_TESTS=1 for local Docker tests")
class ProjectIntegration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.config = json.loads(Path("examples/ledger.json").read_text())
        shutil.copytree("examples/ledger", self.root / "ledger")
        (self.root / "ledger" / "unlisted.py").write_text("raise AssertionError()")
        self.record = self.root / "raw.json"

    def perform(self, action="audit", code=0):
        config = self.root / "config.json"
        config.write_text(json.dumps(self.config))
        result = subprocess.run([sys.executable, "-m", "reprolab", action, config,
                                 "--trusted-project", "--record", self.record],
                                capture_output=True, text=True, timeout=180)
        self.assertEqual(result.returncode, code, (result.stderr, result.stdout))
        record = json.loads(self.record.read_bytes())
        remaining = subprocess.check_output(
            ["docker", "ps", "-aq", "--no-trunc", "--filter", "label=reprolab.audit"],
            text=True, timeout=15).splitlines()
        runs = [record] if action == "audit" else [
            record["baseline"], record["baseline_repeat"],
            *(item["audit"] for item in record["trials"] if item["audit"])]
        self.assertEqual(len(runs), len({run["container_id"] for run in runs}))
        for run in runs:
            self.assertNotIn(run["container_id"], remaining)
            self.assertEqual(run["cleanup"]["status"], "absent")
            self.assertTrue(run["transfer_verified"])
            self.assertEqual(run["project"], record["project"])
            self.assertEqual(run["isolation"]["Memory"], 192 * 1024**2)
            self.assertEqual(run["isolation"]["NanoCpus"], 750000000)
            self.assertEqual(run["isolation"]["PidsLimit"], 32)
            self.assertEqual(run["isolation"]["NetworkMode"], "none")
            self.assertEqual(run["isolation"]["user"], "65534:65534")
        return record

    def test_project_trials_and_reports(self):
        self.config["project"]["name"] = "Ledger <example>"
        record = self.perform("experiment")
        self.assertEqual(record["baseline_check"]["finding"], "unchanged")
        stage = record["baseline"]["execute"]
        self.assertEqual(stage["context"]["cwd"], "/tmp/project/data")
        self.assertEqual(base64.b64decode(stage["stdout_base64"]).decode(),
                         "Reading list · 00:00\napple 1\nlime 1\npear 2\n")
        self.assertEqual(len(record["project"]["files"]), 4)
        for trial in record["trials"]:
            if trial["id"] == "python-version":
                if not record["baseline"]["container_runtime"]["alternate_python"]:
                    self.assertEqual(trial["finding"], "skipped")
                    self.assertEqual(trial["assessment"], "not_evaluated")
                continue
            expected = self.config["experiments"][trial["id"]]["expected"]
            self.assertEqual(trial["finding"], expected, trial["id"])
            self.assertEqual(trial["assessment"], "as_expected")
            context = trial["audit"]["execute"]["context"]
            original = stage["context"]
            before, after = original | original["env"], context | context["env"]
            self.assertEqual({k for k in before if k != "env" and before[k] != after[k]},
                             {trial["factor"]})
        machine, page = self.root / "report.json", self.root / "report.html"
        subprocess.run([sys.executable, "-m", "reprolab", "report", self.record,
                        "--json", machine, "--html", page], check=True, capture_output=True)
        report = json.loads(machine.read_bytes())
        self.assertIn("Ledger &lt;example&gt;", page.read_text())
        self.assertIn(record["project"]["source_sha256"], page.read_text())
        self.assertEqual(report["project"]["config_sha256"], record["project"]["config_sha256"])
        self.assertEqual([x["finding"] for x in report["trials"]],
                         [x["finding"] for x in record["trials"]])
        self.assertNotIn("LEDGER_STYLE=", page.read_text())
        self.assertTrue(all(d["evidence"] for d in report["diagnostics"]))

    def test_allowlist_and_truncation(self):
        self.config.update(max_output_bytes=4, execute=["python", "-c",
            "from pathlib import Path; assert not Path('../unlisted.py').exists(); print('abcdef')"])
        stage = self.perform()["execute"]
        self.assertTrue(stage["stdout_truncated"])
        self.assertEqual(base64.b64decode(stage["stdout_base64"]), b"abcd")

    def test_missing_dependency_during_install(self):
        self.config["install"] = ["python", "-c", "import reprolab_intentionally_absent"]
        record = self.perform(code=1)
        self.assertEqual(record["outcome"], "install_failed")
        self.assertIn(b"ModuleNotFoundError", base64.b64decode(record["install"]["stderr_base64"]))
        self.assertEqual(record["execute"]["status"], "skipped")

    def test_execution_failed(self):
        self.config["execute"] = ["python", "-c", "raise SystemExit(7)"]
        record = self.perform(code=1)
        self.assertEqual(record["outcome"], "execute_failed")
        self.assertEqual(record["execute"]["exit_code"], 7)

    def test_execution_timeout(self):
        self.config.update(execute_timeout=1, execute=["python", "-c", "import time; time.sleep(10)"])
        record = self.perform(code=124)
        self.assertEqual(record["outcome"], "execute_timeout")
        self.assertIsNone(record["execute"]["exit_code"])
