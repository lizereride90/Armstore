from __future__ import annotations

import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

from armstore.installer import InstallError, Installer


def completed(command: list[str], code: int = 0, stdout: str = "", stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(command, code, stdout, stderr)


class DebInstallerTests(unittest.TestCase):
    def test_rejects_x86_before_audit_or_apt(self) -> None:
        installer = Installer()
        with patch.object(installer, "_deb_field", return_value="amd64"), patch.object(installer, "_audit_dpkg") as audit:
            with self.assertRaisesRegex(InstallError, "Incompatible.*amd64"):
                installer._install_deb(Path("fake.deb"), "test", "1")
        audit.assert_not_called()

    def test_audit_stops_without_repair(self) -> None:
        installer = Installer()
        with patch.object(installer, "_run", return_value=completed(["dpkg"], stdout="package is half-configured\n")):
            with self.assertRaisesRegex(InstallError, "will not repair"):
                installer._audit_dpkg()

    def test_apt_error_retains_stdout_stderr_and_exit_code(self) -> None:
        installer = Installer()
        responses = iter([
            completed([], stdout="arm64\n"), completed([], stdout="demo\n"), completed([], stdout="1.0\n"),
            completed([], stdout=""), completed([], code=2, stdout="dpkg: dependency problems", stderr="real dpkg failure"),
        ])
        with patch("armstore.installer.os.geteuid", return_value=0), patch.object(installer, "_run", side_effect=lambda *args, **kwargs: next(responses)):
            with self.assertRaises(InstallError) as caught:
                installer._install_deb(Path("fake.deb"), "test", "1")
        self.assertIn("exit 2", str(caught.exception))
        self.assertIn("dependency problems", str(caught.exception))
        self.assertIn("real dpkg failure", str(caught.exception))

    def test_noninteractive_environment(self) -> None:
        env = Installer._apt_environment()
        self.assertEqual(env["DEBIAN_FRONTEND"], "noninteractive")
        self.assertEqual(env["DEBCONF_NONINTERACTIVE_SEEN"], "true")


if __name__ == "__main__":
    unittest.main()
