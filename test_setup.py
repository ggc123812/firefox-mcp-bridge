"""Exercise installer ownership rules without changing user settings."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import os
from tools import setup_bridge as setup


class Setup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        env = base / "venv"
        swap = patch.multiple(
            setup,
            CONFIG=base / "config.toml",
            UNIT=base / "example.service",
            RUNTIME=base,
            ENV=env,
            PY=env / "bin/python",
            MARKER=env / "owner",
        )
        swap.start()
        self.addCleanup(swap.stop)
        old = os.umask(0o077)
        self.addCleanup(os.umask, old)

    def invoke(self, action):
        with patch.object(sys, "argv", ["setup", action]), patch.object(
            setup, "run"
        ) as run, patch("shutil.which", return_value="/bin/tool"):
            setup.main()
            return run.call_args_list

    def test_round_trip(self):
        original = b'[other]\nname = "test"\n'
        setup.CONFIG.write_bytes(original)
        calls = self.invoke("install")
        self.assertIn(
            ("systemctl", "--user", "enable", "--now", setup.UNIT.name),
            [c.args for c in calls],
        )
        self.invoke("install")
        self.assertEqual(setup.CONFIG.read_text().count(setup.BLOCK), 1)
        self.assertEqual(setup.UNIT.read_text(), setup.SERVICE)
        self.invoke("uninstall")
        self.assertEqual(setup.CONFIG.read_bytes(), original)
        self.assertFalse(setup.UNIT.exists())
        self.assertFalse(setup.ENV.exists())

    def test_foreign_config(self):
        setup.CONFIG.write_text('[mcp_servers.firefox_web]\ncommand="other"')
        for action in ("install", "uninstall"):
            with self.assertRaises(SystemExit):
                self.invoke(action)
        self.assertIn('"other"', setup.CONFIG.read_text())

    def test_foreign_service(self):
        setup.UNIT.write_text("Other service")
        with self.assertRaises(SystemExit):
            self.invoke("install")
        self.assertEqual(setup.UNIT.read_text(), "Other service")


if __name__ == "__main__":
    unittest.main()
