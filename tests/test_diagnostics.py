import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reprolab.audit import audit
from reprolab.diagnostics import audit_findings, experiment_findings
from reprolab.guidance import analyze


class GuidanceTests(unittest.TestCase):
    def test_static_cli_never_executes(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "executed"
            source = Path(tmp) / "sample.py"
            source.write_text(f"open({str(marker)!r}, 'w')\nopen(file='input.txt')\n")
            result = subprocess.run(
                [sys.executable, "-m", "reprolab", "analyze", source],
                check=True, capture_output=True, timeout=10,
            )
            self.assertFalse(marker.exists())
            data = json.loads(result.stdout)
            self.assertEqual(len(data["hints"]), 1)
            hint = data["hints"][0]
            self.assertEqual((hint["line"], hint["trial"]), (2, "cwd"))
            self.assertNotIn("diagnostics", data)

    def test_pathlib_aliases_and_order(self):
        result = analyze("""import pathlib as p
from pathlib import Path as P
p.Path('a').read_bytes()
P('b').write_text('x')
""", "sample.py")
        self.assertEqual([h["line"] for h in result["hints"]], [3, 4])

    def test_ambiguous_and_absolute_paths(self):
        result = analyze("""from pathlib import Path
Path('x', '/absolute').read_text()
Path(__file__).with_name('a').read_text()
open('/tmp/a')
open(variable)
obj.open('a')
# open('a')
""", "sample.py")
        self.assertEqual(result["hints"], [])
        self.assertEqual(analyze("def open(x): pass\nopen('x')", "x")["hints"], [])

    @patch("reprolab.audit.run_audit", return_value={"outcome": "success"})
    @patch("reprolab.audit.load_inputs", return_value=({"fixture": "bad.py"}, "if :"))
    def test_syntax_error_does_not_abort_audit(self, inputs, run):
        result = audit(Path("config.json"))
        run.assert_called_once()
        self.assertEqual(result["analysis"]["error"]["rule_id"], "AST002")
        self.assertEqual(result["diagnostics"], [])


class DiagnosticTests(unittest.TestCase):
    def test_incomplete_baseline(self):
        result = experiment_findings({"baseline": {"outcome": "success"}})
        self.assertEqual(result[0]["status"], "inconclusive")

    def test_insufficient_trial_evidence(self):
        for outcome in ("inconclusive", "execution_failure", "infrastructure_failure"):
            record = {
                "baseline": {"outcome": "success"}, "baseline_repeat": {"outcome": "success"},
                "baseline_check": {"finding": "unchanged"},
                "trials": [{"id": "cwd", "finding": outcome, "audit": None}],
            }
            finding = experiment_findings(record)[0]
            self.assertEqual(finding["status"], "inconclusive")
            self.assertNotIn("hypothesis", finding)

    def test_audit_failure_and_timeout(self):
        for outcome, status, rule in (("install_failed", "completed", "RUN001"),
                                      ("execute_timeout", "timeout", "RUN002")):
            step = outcome.split("_")[0]
            record = {"outcome": outcome, step: {"status": status, "exit_code": None}}
            finding = audit_findings(record)[0]
            self.assertEqual(finding["rule_id"], rule)
            self.assertIn(step, finding["evidence"])
        self.assertEqual(audit_findings({"outcome": "cleanup_failed"})[0]["status"],
                         "inconclusive")
