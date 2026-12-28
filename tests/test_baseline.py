import base64
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reprolab.runner import run_command


class ChildContextTests(unittest.TestCase):
    def test_child_context_leaves_parent_unchanged(self):
        script = (
            "import os; print(os.getcwd()); print(os.environ['RL_KEEP']); "
            "print(os.environ['RL_CHANGE']); print(os.environ['RL_NEW'])"
        )
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, RL_KEEP="keep", RL_CHANGE="before"
        ):
            before = os.environ.copy()
            parent = Path.cwd()
            result = run_command(
                [sys.executable, "-c", script], cwd=Path(directory),
                env={"RL_CHANGE": "after", "RL_NEW": "added"},
            )
            self.assertEqual(result.stdout.decode().splitlines(),
                             [directory, "keep", "after", "added"])
            self.assertEqual(os.environ, before)
            self.assertEqual(Path.cwd(), parent)

    def test_unusable_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            for cwd in (Path(directory) / "missing", Path(__file__)):
                with self.subTest(cwd=cwd):
                    result = run_command([sys.executable, "-V"], cwd=cwd)
                    self.assertEqual(result.status, "launch_error")
                    self.assertIsNone(result.exit_code)
                    self.assertTrue(result.error)

    def test_invalid_context(self):
        for cwd in ("", "a\0b"):
            with self.subTest(cwd=cwd), self.assertRaises(ValueError):
                run_command([sys.executable, "-V"], cwd=cwd)
        for env in ({"": "v"}, {"a=b": "v"}, {"a\0": "v"}, {"a": "\0"}):
            with self.subTest(env=env), self.assertRaises(ValueError):
                run_command([sys.executable, "-V"], env=env)
        for kwargs in ({"cwd": 1}, {"env": []}, {"env": {3: "v"}}, {"env": {"x": 3}}):
            with self.subTest(kwargs=kwargs), self.assertRaises(TypeError):
                run_command([sys.executable, "-V"], **kwargs)


class BaselineTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.path = self.directory / "baseline.json"

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "reprolab", "run", *args],
            capture_output=True, text=True, timeout=15,
        )

    def record(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def test_context_and_argument_boundaries(self):
        script = (
            "import json, os, sys; print(json.dumps([os.getcwd(), "
            "os.environ['RL_VALUE'], os.environ['RL_EMPTY'], sys.argv[1:]]))"
        )
        args = ["a b", "", "--timeout", "--", "$HOME", "*.py"]
        command = [sys.executable, "-c", script, *args]
        with patch.dict(os.environ, RL_PRIVATE="inherited-marker"):
            response = self.cli(
                "--cwd", self.directory, "--timeout", "5.5",
                "--env", "RL_VALUE=old", "--env", "RL_VALUE=a=b", "--env", "RL_EMPTY=",
                "--record", self.path, "--", *command,
            )
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertIn("completed", response.stdout)
        record = self.record()
        self.assertEqual(record["schema_version"], 1)
        self.assertEqual(record["command"], command)
        self.assertEqual(record["cwd"], str(self.directory))
        self.assertEqual(record["env_overrides"], {"RL_VALUE": "a=b", "RL_EMPTY": ""})
        self.assertNotIn("inherited-marker", self.path.read_text())
        self.assertEqual(record["timeout_seconds"], 5.5)
        self.assertEqual(record["host"]["python_executable"], sys.executable)
        self.assertEqual(record["host"]["system"], "Linux")
        self.assertIsNone(record["target_runtime"])
        self.assertGreaterEqual(record["duration_seconds"], 0)
        self.assertEqual(json.loads(base64.b64decode(record["stdout_base64"])),
                         [str(self.directory), "a=b", "", args])

    def test_binary_round_trip(self):
        script = "import os; os.write(1, bytes(range(256))); os.write(2, bytes(range(255,-1,-1)))"
        response = self.cli("--record", self.path, "--", sys.executable, "-c", script)
        self.assertEqual(response.returncode, 0, response.stderr)
        self.assertNotIn("\x1b", response.stdout)
        record = self.record()
        self.assertEqual(record["cwd"], os.getcwd())
        self.assertEqual(record["env_overrides"], {})
        self.assertEqual(base64.b64decode(record["stdout_base64"]), bytes(range(256)))
        self.assertEqual(base64.b64decode(record["stderr_base64"]), bytes(range(256))[::-1])

    def test_nonzero(self):
        response = self.cli("--record", self.path, "--", sys.executable, "-c", "raise SystemExit(7)")
        self.assertEqual(response.returncode, 1)
        record = self.record()
        self.assertEqual(record["status"], "completed")
        self.assertEqual(record["exit_code"], 7)
        self.assertIsNone(record["error"])

    def test_timeout(self):
        response = self.cli("--timeout", "0.2", "--record", self.path, "--",
                            sys.executable, "-c", "import time; time.sleep(10)")
        self.assertEqual(response.returncode, 124)
        self.assertEqual(self.record()["status"], "timeout")
        self.assertIsNone(self.record()["exit_code"])

    def test_launch_failure(self):
        response = self.cli("--record", self.path, "--", self.directory / "missing")
        self.assertEqual(response.returncode, 125)
        record = self.record()
        self.assertEqual(record["status"], "launch_error")
        self.assertIsNone(record["exit_code"])
        self.assertTrue(record["error"])

    def test_refuse_existing_record_before_launch(self):
        self.path.write_text("original")
        marker = self.directory / "marker"
        response = self.cli("--record", self.path, "--", sys.executable, "-c",
                            "import pathlib, sys; pathlib.Path(sys.argv[1]).touch()", marker)
        self.assertEqual(response.returncode, 2)
        self.assertFalse(marker.exists())
        self.assertEqual(self.path.read_text(), "original")

    def test_record_write_failure(self):
        response = self.cli("--record", self.directory / "missing" / "record.json",
                            "--", sys.executable, "-V")
        self.assertEqual(response.returncode, 2)
        self.assertIn("Cannot save record", response.stderr)
        self.assertNotIn("Traceback", response.stderr)

    def test_invalid_cli(self):
        for options in ([], ["--env", "BAD"], ["--env", "=value"],
                        ["--timeout", "nan"], ["--timeout", "1e100"]):
            args = [*options, "--", sys.executable, "-V"] if options else [sys.executable]
            with self.subTest(args=args):
                response = self.cli(*args)
                self.assertEqual(response.returncode, 2)
                self.assertIn("error:", response.stderr)

    def test_summary_without_record(self):
        response = self.cli("--", sys.executable, "-c", "print('hello')")
        self.assertEqual(response.returncode, 0)
        self.assertIn("hello", response.stdout)

    def test_cli_capture_limit(self):
        response = self.cli("--record", self.path, "--max-output-bytes", "3", "--",
                            sys.executable, "-c", "print('abc')")
        self.assertEqual(response.returncode, 0)
        self.assertIn("stdout truncated", response.stderr)
        result = self.record()
        self.assertTrue(result["stdout_truncated"])
        self.assertFalse(result["stderr_truncated"])
        self.assertEqual(result["max_output_bytes"], 3)
        self.assertEqual(base64.b64decode(result["stdout_base64"]), b"abc")
        self.assertIn("Exit code: 0", response.stdout)
