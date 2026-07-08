import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from water_buddy.services.startup import StartupStatus, build_startup_command, enable_startup, disable_startup


class TestStartupService(unittest.TestCase):
    def test_build_startup_command_prefers_pythonw(self):
        with tempfile.TemporaryDirectory() as tmp:
            pythonw = Path(tmp) / "pythonw.exe"
            pythonw.write_text("", encoding="utf-8")
            with mock.patch.object(sys, "executable", str(Path(tmp) / "python.exe")):
                command = build_startup_command(str(Path(tmp) / "main.py"))

            self.assertEqual(command, f'"{pythonw}" "{Path(tmp) / "main.py"}"')

    def test_enable_startup_reports_unsupported_platform(self):
        with mock.patch.object(sys, "platform", "linux"):
            status = enable_startup("main.py")

        self.assertIsInstance(status, StartupStatus)
        self.assertFalse(status.enabled)
        self.assertEqual(status.state, "unsupported")

    def test_disable_startup_reports_unsupported_platform(self):
        with mock.patch.object(sys, "platform", "linux"):
            status = disable_startup()

        self.assertFalse(status.enabled)
        self.assertEqual(status.state, "unsupported")


if __name__ == "__main__":
    unittest.main()
