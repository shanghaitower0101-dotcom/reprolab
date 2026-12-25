"""Configuration and simulated infrastructure errors, without starting Docker."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reprolab import docker
from reprolab.audit import audit, load_config
from reprolab.runner import ExecutionResult


CONFIG = Path("fixtures/success.json")


class AuditTests(unittest.TestCase):
    def test_reject_unknown_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.json"
            for change in ({"image": "another:latest"}, {"fixture": "../demo.py"},
                           {"install": "pip install"}, {"execute": [""]},
                           {"execute_timeout": True}, {"install_timeout": 0},
                           {"mount": "/home"}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    path.write_text(json.dumps(load_config(CONFIG) | change))
                    load_config(path)

    @patch("reprolab.docker.run_command")
    def test_unavailable_client_or_daemon(self, run):
        for status, code, error in (("launch_error", None, "no docker"),
                                    ("completed", 1, None), ("timeout", None, None)):
            with self.subTest(status=status):
                run.return_value = ExecutionResult(
                    ("docker",), status, b"", b"daemon unreachable", code, 0.1, error
                )
                record = audit(CONFIG)
                self.assertEqual(record["outcome"], "infrastructure_error")
                self.assertEqual(record["install"]["status"], "skipped")
                self.assertEqual(record["cleanup"]["status"], "not_required")

    @patch("reprolab.docker.docker")
    def test_unavailable_image_never_pulls(self, cli):
        cli.side_effect = [b"29", docker.DockerError("no image")]
        record = audit(CONFIG)
        self.assertIn("python:3.12-slim", record["error"])
        self.assertEqual([call.args[0] for call in cli.call_args_list], ["version", "image"])

    @patch("reprolab.docker.docker", return_value=b"id")
    def test_create_pins_image_and_omits_mounts(self, cli):
        docker.create("test", "sha256:fixture", 120)
        args = cli.call_args.args
        self.assertIn("sha256:fixture", args)
        self.assertIn("--pull=never", args)
        self.assertIn("--rm", args)
        self.assertIn("--cap-drop=ALL", args)
        self.assertIn("--security-opt=no-new-privileges", args)
        self.assertFalse(any(arg.startswith(("--mount", "--volume", "-v", "--privileged"))
                             for arg in args))

    @patch("reprolab.docker.docker")
    def test_removal_failure_retries_and_verifies(self, cli):
        cli.side_effect = [docker.DockerError("busy"), b"container", b"removed", b""]
        result = docker.cleanup("test")
        self.assertEqual(result, {"status": "absent", "errors": ["busy"]})
        self.assertEqual([call.args[0] for call in cli.call_args_list], ["rm", "ps", "rm", "ps"])

    @patch("reprolab.docker.docker", side_effect=docker.DockerError("daemon offline"))
    def test_unverified_cleanup_fails(self, cli):
        self.assertEqual(docker.cleanup("test")["status"], "failed")

    @patch("reprolab.docker.docker", return_value=b"29")
    @patch("reprolab.docker.inspect_image", return_value={"id": "image"})
    @patch("reprolab.docker.create", side_effect=docker.DockerError("create timed out"))
    @patch("reprolab.docker.cleanup", return_value={"status": "absent"})
    def test_failure_after_create_attempt(self, cleanup, create, image, cli):
        record = audit(CONFIG)
        cleanup.assert_called_once_with(record["container_name"])
        self.assertEqual(record["outcome"], "infrastructure_error")
        self.assertEqual(record["execute"]["status"], "skipped")

    def test_stage_transport_failure_and_cleanup_failure(self):
        with patch.object(docker, "docker") as cli, patch.object(
            docker, "inspect_image", return_value={"id": "image"}
        ), patch.object(docker, "isolation", return_value={}):
            cli.side_effect = [
                b"29", b"id", b"started", b"{}", docker.DockerError("transport failed"),
                b"", b"id", b"", b"id",
            ]
            record = audit(CONFIG)
        self.assertEqual(record["outcome"], "cleanup_failed")
        self.assertEqual(record["prior_outcome"], "infrastructure_error")
        self.assertEqual(record["install"]["status"], "infrastructure_error")
        self.assertEqual(record["execute"]["status"], "skipped")
