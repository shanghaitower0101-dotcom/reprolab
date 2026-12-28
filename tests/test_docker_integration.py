"""Opt in with REPROLAB_DOCKER_TESTS=1. Docker errors then fail the suite."""

import base64
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from reprolab import docker
from reprolab.audit import audit


@unittest.skipUnless(os.environ.get("REPROLAB_DOCKER_TESTS") == "1",
                     "set REPROLAB_DOCKER_TESTS=1 for real Docker audits")
class DockerIntegration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)

    def containers(self):
        return set(subprocess.check_output(
            ["docker", "ps", "-a", "--filter", "label=reprolab.audit", "--format", "{{.Names}}"],
            text=True, timeout=15,
        ).splitlines())

    def perform(self, case, code, **changes):
        config = json.loads(Path(f"fixtures/{case}.json").read_text())
        config.update(changes)
        source = self.directory / "audit.json"
        source.write_text(json.dumps(config))
        output = self.directory / f"{len(list(self.directory.iterdir()))}.json"
        command = [sys.executable, "-m", "reprolab", "audit", source, "--record", output]
        if code == 130:
            before = self.containers()
            with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                try:
                    deadline = time.monotonic() + 30
                    while time.monotonic() < deadline and proc.poll() is None:
                        names = self.containers() - before
                        if names and any(line.split()[1:] == ["python", "fixture.py", "sleep"]
                                         for line in subprocess.run(
                            ["docker", "top", next(iter(names)), "-eo", "pid,args"],
                            text=True, timeout=10, capture_output=True,
                        ).stdout.splitlines()):
                            proc.send_signal(signal.SIGTERM)
                            break
                        time.sleep(0.2)
                finally:
                    stdout, stderr = proc.communicate(timeout=60)
                self.assertEqual(proc.returncode, code, (stdout, stderr))
        else:
            response = subprocess.run(command, capture_output=True, timeout=90)
            self.assertEqual(response.returncode, code, (response.stdout, response.stderr))
        record = json.loads(output.read_text())
        self.assertNotIn(record["container_name"], self.containers())
        self.assertEqual(record["cleanup"]["status"], "absent")
        return record

    def test_offline_install_twice(self):
        first = self.perform("success", 0)
        second = self.perform("success", 0)
        self.assertNotEqual(first["container_id"], second["container_id"])
        for record in (first, second):
            self.assertEqual(record["kind"], "audit")
            self.assertEqual(record["schema_version"], 1)
            self.assertEqual(record["outcome"], "success")
            self.assertTrue(record["container_runtime"]["python"].startswith("3.12."))
            self.assertRegex(record["image"]["id"], r"^sha256:[0-9a-f]{64}$")
            self.assertRegex(record["image"]["digest"], r"^python@sha256:[0-9a-f]{64}$")
            self.assertIn(b"Successfully installed", base64.b64decode(record["install"]["stdout_base64"]))
            stage = record["execute"]
            self.assertEqual(base64.b64decode(stage["stdout_base64"]), b"offline package imported\n")
            self.assertEqual(base64.b64decode(stage["stderr_base64"]), b"\xff\x00\n")

    def test_install_failed(self):
        record = self.perform("install-failure", 1)
        self.assertEqual(record["outcome"], "install_failed")
        self.assertEqual(record["install"]["exit_code"], 7)
        self.assertEqual(record["execute"]["status"], "skipped")
        self.assertEqual(record["execute"]["reason"], "install_failed")

    def test_capture_limit_is_separate_from_transport(self):
        script = "import os; os.write(1,b'a'*2000000); os.write(2,b'b'*2000000)"
        record = self.perform("success", 0, install=["python", "-V"],
                              execute=["python", "-c", script], max_output_bytes=1024)
        stage = record["execute"]
        for name, value in (("stdout", b"a"), ("stderr", b"b")):
            self.assertTrue(stage[name + "_truncated"])
            self.assertEqual(base64.b64decode(stage[name + "_base64"]), value * 1024)

    def test_execution_failed(self):
        record = self.perform("execution-failure", 1)
        self.assertEqual(record["outcome"], "execute_failed")
        self.assertEqual(record["install"]["exit_code"], 0)
        self.assertEqual(record["execute"]["exit_code"], 9)

    def test_timeout(self):
        record = self.perform("timeout", 124)
        self.assertEqual(record["outcome"], "execute_timeout")
        self.assertIsNone(record["execute"]["exit_code"])
        self.assertEqual(base64.b64decode(record["execute"]["stdout_base64"]), b"waiting\n")

    def test_install_timeout(self):
        record = self.perform("success", 124, install=["python", "fixture.py", "sleep"],
                              install_timeout=1)
        self.assertEqual(record["outcome"], "install_timeout")
        self.assertEqual(record["execute"]["reason"], "install_timeout")

    def test_docker_client_timeout_removes_running_workload(self):
        # Shorten only the outer deadline. Both the client and workload are real.
        original = docker.run_command

        def shorten(command, *, timeout, **kwargs):
            if command[-2:] == ["fixture.py", "sleep"]:
                timeout = 1
            return original(command, timeout=timeout, **kwargs)

        config = json.loads(Path("fixtures/timeout.json").read_text())
        config.update(install=["python", "-V"], execute_timeout=45)
        source = self.directory / "transport.json"
        source.write_text(json.dumps(config))
        with patch.object(docker, "run_command", shorten):
            record = audit(source)
        self.assertEqual(record["outcome"], "infrastructure_error")
        self.assertIn("docker exec (timeout)", record["error"])
        self.assertEqual(record["cleanup"]["status"], "absent")
        self.assertNotIn(record["container_name"], self.containers())

    def test_target_exit_125_is_not_docker_failure(self):
        record = self.perform("success", 1, install=["python", "-c", "raise SystemExit(125)"])
        self.assertEqual(record["outcome"], "install_failed")
        self.assertEqual(record["install"]["exit_code"], 125)

    def test_interruption(self):
        record = self.perform("timeout", 130, install=["python", "-V"], execute_timeout=45)
        self.assertEqual(record["outcome"], "interrupted")

    def test_isolation(self):
        probe = """
import errno, os, socket
from pathlib import Path
assert os.getuid() == os.getgid() == 65534
status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines())
assert int(status['CapEff'], 16) == 0
assert int(status['NoNewPrivs']) == 1
assert int(status['Seccomp']) == 2
assert {name for _, name in socket.if_nameindex()} == {'lo'}
assert not Path('/var/run/docker.sock').exists()
assert os.statvfs('/').f_flag & os.ST_RDONLY
try:
    Path('/var/tmp/write-test').touch()
except OSError as exc:
    assert exc.errno == errno.EROFS
else:
    raise AssertionError('writable root')
Path('/tmp/write-test').touch()
fs = os.statvfs('/tmp')
assert fs.f_blocks * fs.f_frsize <= 96 * 1024**2
"""
        record = self.perform("success", 0, install=["python", "-V"],
                              execute=["python", "-c", probe])
        controls = record["isolation"]
        self.assertTrue(controls["ReadonlyRootfs"])
        self.assertEqual(controls["NetworkMode"], "none")
        self.assertEqual(controls["PidsLimit"], 64)
        self.assertEqual(controls["Memory"], 256 * 1024**2)
        self.assertEqual(controls["NanoCpus"], 10**9)
