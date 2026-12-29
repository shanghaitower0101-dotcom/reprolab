"""Run from discovery or against an installed wheel outside the checkout."""

import hashlib
import subprocess
import sys
import unittest
from pathlib import Path

from reprolab import __version__
from reprolab.audit import RESOURCES, load_inputs
from reprolab.pilot import MODES, PROTOCOL_HASH, SOURCE_HASH, configuration


class DistributionTests(unittest.TestCase):
    def cli(self, *args):
        return subprocess.run([sys.executable, "-m", "reprolab", *args],
                              capture_output=True, text=True, timeout=10)

    def test_version(self):
        result = self.cli("--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), f"reprolab {__version__}")

    def test_resource_location_and_arguments(self):
        result = self.cli("resources")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(Path(result.stdout.strip()), RESOURCES)
        self.assertTrue(RESOURCES.is_absolute())
        self.assertEqual(self.cli("resources", "--", "ignored").returncode, 2)

    def test_pinned_pilot_inputs(self):
        protocol = (RESOURCES / "docs/PILOT_PROTOCOL.md").read_bytes()
        self.assertEqual(hashlib.sha256(protocol).hexdigest(), PROTOCOL_HASH)
        for mode in MODES:
            config, source = load_inputs(RESOURCES / f"fixtures/{mode}.json")
            self.assertEqual(config, configuration(mode))
            self.assertEqual(hashlib.sha256(source.encode()).hexdigest(), SOURCE_HASH)

    def test_audit_inputs(self):
        for name in ("success", "install-failure", "execution-failure", "timeout"):
            config, source = load_inputs(RESOURCES / f"fixtures/{name}.json")
            self.assertEqual(config["fixture"], "demo.py")
            self.assertTrue(source)

    def test_reviewed_demonstrations(self):
        for name in ("ledger", "minimal"):
            path = RESOURCES / f"examples/{name}.json"
            with self.assertRaisesRegex(ValueError, "trusted-project"):
                load_inputs(path)
            config, snapshot = load_inputs(path, trusted_project=True)
            self.assertCountEqual(config["project"]["files"], snapshot.identity["files"])


if __name__ == "__main__":
    unittest.main()
