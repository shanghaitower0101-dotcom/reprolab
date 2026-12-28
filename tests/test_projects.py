"""Project input validation and evidence checks without starting any container."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from reprolab import docker, projects
from reprolab.audit import audit, load_inputs
from reprolab.experiments import assessment, experiment


class ProjectInputs(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.path = self.root / "project.json"
        self.source = self.root / "code"
        self.source.mkdir()
        (self.source / "main.py").write_text("raise AssertionError('must not execute on host')")
        (self.source / "module.py").write_text("open('x')\n")
        self.config = {
            "image": docker.IMAGE,
            "project": {"root": "code", "name": "test", "provenance": "local unit test",
                        "files": ["module.py", "main.py"]},
            "install": ["python", "-V"], "execute": ["python", "main.py"],
            "install_timeout": 3, "execute_timeout": 4,
        }

    def load(self, **overrides):
        self.path.write_text(json.dumps(self.config | overrides))
        return load_inputs(self.path, trusted_project=True)[1]

    def test_allowlist_fingerprints_and_static_analysis(self):
        (self.source / ".env").write_text("unrelated")
        (self.source / "unrelated.py").write_text("1 / 0")
        data = self.load()
        self.assertEqual(list(json.loads(data.payload)), ["main.py", "module.py"])
        self.assertEqual(data.analysis["hints"][0]["source"], "module.py")
        changed = self.load(execute_timeout=1)
        self.assertEqual(data.identity["source_sha256"], changed.identity["source_sha256"])
        self.assertNotEqual(data.identity["config_sha256"], changed.identity["config_sha256"])
        (self.source / "module.py").write_text("pass")
        self.assertNotEqual(data.identity["source_sha256"], self.load().identity["source_sha256"])
        self.assertIn("module.py", data.identity["files"])

    def test_explicit_trust_required_before_transfer(self):
        self.path.write_text(json.dumps(self.config))
        with patch.object(docker, "docker") as cli, patch.object(projects, "snapshot") as read:
            for command in (audit, experiment):
                with self.assertRaisesRegex(ValueError, "trusted-project"):
                    command(self.path)
            cli.assert_not_called()
            read.assert_not_called()

    def test_path_filters(self):
        for name in ("../outside.py", "/etc/passwd", "a/../b.py", "a//b.py", "./bad.py",
                     "C:\\file.py", ".git/config.py", ".env", "venv/code.py", "a/__pycache__/x.py",
                     "id_rsa.txt", "credentials.json", "fake.so", "link\0.py", "a/.hidden.py"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.load(project=dict(self.config["project"], files=["main.py", name]))
        for root in ("..", "/tmp", "code/..", "code/.git", ""):
            with self.subTest(root=root), self.assertRaises(ValueError):
                self.load(project=dict(self.config["project"], root=root))

    def test_entry_types_and_parent_links(self):
        os.symlink("main.py", self.source / "linked.py")
        os.symlink(".", self.source / "dir")
        os.symlink("code", self.root / "other")
        os.link(self.source / "module.py", self.source / "hard.py")
        os.mkfifo(self.source / "pipe.py")
        (self.source / "folder.py").mkdir()
        for name in ("linked.py", "dir/main.py", "hard.py", "folder.py", "pipe.py", "missing.py"):
            with self.subTest(name=name), self.assertRaises((ValueError, OSError)):
                self.load(project=dict(self.config["project"], files=[name]))
        with self.assertRaises(OSError):
            self.load(project=dict(self.config["project"], root="other", files=["main.py"]))

    def test_size_and_count(self):
        source = self.config["project"]
        for names in ([], ["main.py"] * 2, [f"{i}.py" for i in range(projects.MAX_FILES + 1)]):
            with self.assertRaises(ValueError):
                self.load(project=dict(source, files=names))
        (self.source / "module.py").write_bytes(b" " * (projects.MAX_FILE + 1))
        with self.assertRaisesRegex(ValueError, "size"):
            self.load()
        (self.source / "module.py").write_bytes(b" " * 50)
        with patch.object(projects, "MAX_TOTAL", 60), self.assertRaisesRegex(ValueError, "size"):
            self.load()

    def test_sensitive_and_binary_content(self):
        for content in (b"\0", b"\xff", b"API_KEY = 'private'", b"-----BEGIN PRIVATE KEY-----",
                        b'{"name":"example", "password":"private"}'):
            (self.source / "module.py").write_bytes(content)
            with self.assertRaises(ValueError):
                self.load()

    def test_invalid_contracts(self):
        for options in ({"fixture": "demo.py"}, {"cwd": "../outside"}, {"cwd": "missing"},
                        {"resources": {"pids": 65}}, {"resources": {"cpu_percent": True}},
                        {"resources": {"memory_mib": 512}}, {"resources": {"mount": "/"}},
                        {"env": {"PATH": "x"}}, {"env": {"API_KEY": "secret"}},
                        {"env": {"PYTHONPATH": "x"}}, {"execute": ["bash", "-c", "true"]},
                        {"experiments": {"env": {"key": "MISSING", "value": "x"}}},
                        {"experiments": {"cwd": {"expected": "bug"}}},
                        {"experiments": {"unknown": {}}}, {"install_timeout": 301}):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.load(**options)
        for key, opts in (("env", {"value": "x"}), ("path", {}), ("permissions", {})):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.load(env={"DATA": "x"}, experiments={key: dict(opts, key="DATA")})

    def test_undeclared_factor_does_not_launch(self):
        self.load(experiments={"cwd": {}})
        with patch.object(docker, "docker") as cli, self.assertRaises(ValueError):
            experiment(self.path, ["env"], trusted_project=True)
        cli.assert_not_called()

    def test_resource_ceiling_and_configuration_limits(self):
        with patch.object(docker, "docker") as cli, self.assertRaises(ValueError):
            docker.create("mock", "mock", 5, {"memory_mib": 257})
        cli.assert_not_called()
        self.path.write_bytes(b" " * (256 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, "256 KiB"):
            load_inputs(self.path, trusted_project=True)
        with self.assertRaisesRegex(ValueError, "32 KiB"):
            self.load(env={f"ITEM{i}": "😀" * 500 for i in range(16)})

    def test_transfer_integrity(self):
        data = self.load()
        with patch.object(docker, "docker", return_value=b"{}") as cli:
            with self.assertRaises(docker.DockerError):
                docker.transfer("test", data)
            self.assertIn("stdin", cli.call_args.kwargs)
            self.assertNotIn(str(self.root), str(cli.call_args.args))

    def test_expectations_do_not_change_findings(self):
        self.assertEqual(assessment(None, "changed_output"), "unspecified")
        self.assertEqual(assessment("unchanged", "changed_output"), "review_needed")
        self.assertEqual(assessment("changed_output", "changed_output"), "as_expected")
        self.assertEqual(assessment("unchanged", "skipped"), "not_evaluated")
