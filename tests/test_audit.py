"""Configuration and simulated infrastructure errors, without starting Docker."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reprolab import docker
from reprolab.audit import audit, load_config, run_audit
from reprolab.experiments import BASELINE
from reprolab.records import result_fields
from reprolab.runner import ExecutionResult


CONFIG = Path("fixtures/success.json")


class AuditTests(unittest.TestCase):
    @patch.object(docker, "docker")
    def test_interpreter_must_match_reported_version(self, cli):
        path = "/usr/bin/python3.11"
        for version in ("3.12.16", "3.10.1", None):
            response = dict(python="3.12.16", alternate_python=[path], verified_versions={path: version})
            cli.side_effect = [b"started", json.dumps(response).encode()]
            with self.subTest(version=version), self.assertRaises(docker.DockerError):
                docker.prepare("mock", "")
        response["verified_versions"][path] = "3.11.9"
        cli.side_effect = [b"started", json.dumps(response).encode()]
        self.assertEqual(docker.prepare("mock", "")["verified_versions"][path], "3.11.9")

    @patch.object(docker, "docker")
    def test_response_validation(self, cli):
        good = result_fields(ExecutionResult(("test",), "completed", b"", b"", 0, 0.1, None))
        for bad in ({"status": "timeout"}, {"exit_code": False}, {"error": "bogus"},
                    {"stderr_base64": "!!"}, {"duration_seconds": float("inf")},
                    {"stdout_truncated": True}, {"command": ["unexpected"]}):
            cli.return_value = json.dumps(good | bad).encode()
            with self.subTest(bad=bad), self.assertRaises(docker.DockerError):
                docker.stage("mock", ["test"], 1)
        for field in good:
            cli.return_value = json.dumps({k: v for k, v in good.items() if k != field}).encode()
            with self.subTest(field=field), self.assertRaises(docker.DockerError):
                docker.stage("mock", ["test"], 1)

    @patch.object(docker, "docker")
    def test_effective_controls_fail_closed(self, cli):
        host = dict(docker.EXPECTED, Privileged=False)
        user = host.pop("user")
        for key in docker.EXPECTED:
            info = dict(HostConfig=host.copy(), Config={"User": user})
            if key == "user":
                info["Config"]["User"] = "0"
            else:
                info["HostConfig"][key] = None
            cli.return_value = json.dumps([info]).encode()
            with self.subTest(key=key), self.assertRaises(docker.DockerError):
                docker.isolation("mock")

    @patch.object(docker, "docker")
    def test_late_container_appears_during_cleanup(self, cli):
        cli.side_effect = [b"", b"late", b"removed", b""]
        self.assertEqual(docker.cleanup("test", uncertain=True)["status"], "absent")
        self.assertEqual([c.args[0] for c in cli.call_args_list], ["ps", "ps", "rm", "ps"])

    @patch.object(docker, "docker", return_value=b"mock")
    @patch.object(docker, "cleanup", return_value={"status": "absent"})
    @patch.object(docker, "isolation", return_value=docker.EXPECTED)
    @patch.object(docker, "prepare", return_value={"python": "3.12.16", "verified_versions": {}})
    @patch.object(docker, "stage")
    def test_invalid_install_or_unverified_interpreter(self, stage, *mocks):
        config = load_config(CONFIG)
        stage.return_value = {"status": "timeout", "exit_code": 0}
        record = run_audit(config, "", image={"id": "mock"})
        self.assertEqual(record["outcome"], "infrastructure_error")
        self.assertEqual(record["execute"]["status"], "skipped")
        stage.return_value = result_fields(ExecutionResult(("test",), "completed", b"", b"", 0, 0, None))
        record = run_audit(config, "", image={"id": "mock"},
                           context=dict(BASELINE, interpreter="/usr/bin/python3.11"))
        self.assertEqual(record["outcome"], "infrastructure_error")
        self.assertIn("Unverified interpreter", record["error"])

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
        cleanup.assert_called_once_with(record["container_name"], uncertain=True)
        self.assertEqual(record["outcome"], "infrastructure_error")
        self.assertEqual(record["execute"]["status"], "skipped")

    def test_stage_transport_failure_and_cleanup_failure(self):
        with patch.object(docker, "docker") as cli, patch.object(
            docker, "inspect_image", return_value={"id": "image"}
        ), patch.object(docker, "isolation", return_value={}):
            cli.side_effect = [
                b"29", b"id", b"started",
                b'{"python":"3.12.16","alternate_python":[],"verified_versions":{}}',
                docker.DockerError("transport failed"),
                b"", b"id", b"", b"id",
            ]
            record = audit(CONFIG)
        self.assertEqual(record["outcome"], "cleanup_failed")
        self.assertEqual(record["prior_outcome"], "infrastructure_error")
        self.assertEqual(record["install"]["status"], "infrastructure_error")
        self.assertEqual(record["execute"]["status"], "skipped")
