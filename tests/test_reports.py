import base64
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from reprolab.html_report import render
from reprolab.reports import build_report


class ReportTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.source = self.root / "record.json"
        self.machine = self.root / "result.json"
        self.page = self.root / "result.html"

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, "-m", "reprolab", *args],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def save(self, **values):
        self.source.write_text(json.dumps({"schema_version": 1, **values}))

    def test_real_baseline_cli_and_binary_evidence(self):
        self.cli("run", "--env", "TOKEN=private-value", "--record", self.source,
                 "--", sys.executable, "-c", r"import os; os.write(1,b'private-value\xff')")
        original = self.source.read_bytes()
        self.cli("report", self.source, "--json", self.machine, "--html", self.page)
        self.assertEqual(original, self.source.read_bytes())
        result = json.loads(self.machine.read_text())
        self.assertEqual(result["outcome"], "success")
        self.assertEqual(result["source_sha256"], hashlib.sha256(original).hexdigest())
        stream = result["runs"][0]["stages"][0]["stdout"]
        self.assertEqual(stream["sha256"], hashlib.sha256(b"private-value\xff").hexdigest())
        self.assertNotIn("preview", stream)
        for file in (self.page, self.machine):
            self.assertNotIn("private-value", file.read_text())
            self.assertIn(stream["sha256"], file.read_text())
            self.assertEqual(file.stat().st_mode & 0o077, 0)

    def test_preview_redaction_and_html_safety(self):
        raw = b'<script>alert("x")</script> &\nabc-private\nTOKEN=very-secret\n'
        self.save(status="completed", exit_code=8, env_overrides={"MY_VAR": "abc-private"},
                  stdout_base64=base64.b64encode(raw).decode(), command=["secret-command"])
        self.cli("report", self.source, "--json", self.machine, "--html", self.page, "--preview")
        for path in (self.machine, self.page):
            text = path.read_text()
            for value in ("very-secret", "abc-private", "secret-command"):
                self.assertNotIn(value, text)
        html = self.page.read_text()
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)
        self.assertIn("failed", html)

    def test_timeout_skipped_and_invalid_base64(self):
        self.save(kind="audit", outcome="install_timeout",
                  install={"status": "timeout", "stderr_base64": "**"},
                  execute={"status": "skipped", "reason": "install_timeout"})
        result = build_report(self.source)
        first, second = result["runs"][0]["stages"]
        self.assertEqual(first["stderr"]["error"], "Invalid Base64")
        self.assertIsNone(first["stdout"])
        self.assertEqual(second["outcome"], "skipped")
        for value in ("install_timeout", "Invalid Base64", "skipped"):
            self.assertIn(value, render(result))

    def test_experiment_parity_and_determinism(self):
        self.save(kind="experiment", outcome="completed",
                  baseline={"outcome": "success"}, baseline_repeat={"outcome": "success"},
                  baseline_check={"finding": "unchanged"},
                  trials=[{"id": "cwd", "finding": "execution_failure",
                           "audit": {"outcome": "execute_failed", "execute": {"exit_code": 1}}}],
                  diagnostics=[{"rule_id": "EXP003", "observation": "changed",
                                "hypothesis": "Relative resource?", "suggestion": "Check paths",
                                "status": "observed", "evidence": ["trials[0].audit.execute.exit_code"]}])
        self.cli("report", self.source, "--json", self.machine, "--html", self.page)
        report = json.loads(self.machine.read_text())
        self.assertEqual(report, build_report(self.source))
        self.assertEqual(self.page.read_text(), render(report))
        for text in ("EXP003", "Relative resource?", "Check paths", "execution_failure",
                     "trials[0].audit.execute.exit_code", "observed"):
            self.assertIn(text, self.page.read_text())

    def test_partial_infrastructure_record(self):
        self.save(kind="experiment", outcome="infrastructure_error",
                  trials=[{"finding": "unchanged"}],
                  diagnostics=[{"status": "observed", "evidence": ["baseline.execute"],
                                "observation": "<img src=x>"}])
        report = build_report(self.source)
        self.assertEqual(report["trials"][0]["finding"], "inconclusive")
        self.assertEqual(report["diagnostics"][0]["status"], "inconclusive")
        self.assertIn("infrastructure_error", render(report))
        self.assertNotIn("<img", render(report))

    def test_malformed_inputs(self):
        for value in ("{", "[]", "{}", '{"schema_version":2}', '{"schema_version":1,"kind":"bad"}',
                      '{"schema_version":1,"kind":"experiment","trials":[5]}'):
            with self.subTest(value=value):
                self.source.write_text(value)
                self.cli("report", self.source, "--html", self.page, code=2)
                self.assertFalse(self.page.exists())

    def test_output_protection(self):
        self.save(status="timeout")
        self.page.write_text("keep")
        self.cli("report", self.source, "--json", self.machine, "--html", self.page, code=2)
        self.assertEqual(self.page.read_text(), "keep")
        self.cli("report", self.source, "--json", self.machine, "--html", self.machine, code=2)
        self.cli("report", self.source, code=2)
        self.assertFalse(self.machine.exists())
