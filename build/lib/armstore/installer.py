from __future__ import annotations

import os
import shutil
import shlex
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from .compatibility import elf_architecture, verify_arm64
from .models import InstalledApp, ReleaseAsset
from .store import Store


class InstallError(RuntimeError):
    pass


def _command_output(result: subprocess.CompletedProcess[str]) -> str:
    """dpkg may put the useful error on stdout, so retain both streams."""
    output = "\n".join(item.strip() for item in (result.stdout, result.stderr) if item and item.strip())
    return output[-8000:] or "No diagnostic output was produced."


class Installer:
    def __init__(self, log: callable | None = None) -> None:
        self.log = log or (lambda message: None)
        self.store = Store()
        self.apps = self.store.root / "apps"
        self.launchers = Path.home() / ".local/share/applications"

    def download(self, asset: ReleaseAsset, directory: Path) -> Path:
        target = directory / asset.name
        self.log(f"Downloading {asset.name}…")
        request = urllib.request.Request(asset.url, headers={"User-Agent": "ARM64-App-Store/0.1"})
        with urllib.request.urlopen(request, timeout=60) as response, target.open("wb") as output:
            total = int(response.headers.get("Content-Length", 0))
            received = 0
            while chunk := response.read(1024 * 256):
                output.write(chunk)
                received += len(chunk)
                if total:
                    self.log(f"Downloaded {received * 100 // total}%")
        return target

    def install_asset(self, asset: ReleaseAsset) -> InstalledApp:
        with tempfile.TemporaryDirectory(prefix="armstore-") as temp:
            return self.install_file(self.download(asset, Path(temp)), asset.repository, asset.release)

    def install_file(self, source: Path, repository: str = "local file", version: str = "local") -> InstalledApp:
        source = source.expanduser().resolve()
        if not source.is_file():
            raise InstallError(f"File not found: {source}")
        suffix = self._format(source)
        self.log(f"Detected {suffix}.")
        if suffix == ".deb":
            return self._install_deb(source, repository, version)
        ok, reason = verify_arm64(source)
        if not ok:
            raise InstallError(reason)
        self.log(reason)
        name = self._name(source)
        destination = self.apps / name
        self.apps.parent.mkdir(parents=True, exist_ok=True)
        staging = Path(tempfile.mkdtemp(prefix=name + "-", dir=str(self.apps.parent)))
        try:
            payload = staging / "payload"
            payload.mkdir(parents=True)
            executable = self._prepare_payload(source, suffix, payload)
            if destination.exists():
                shutil.rmtree(destination)
            self.apps.mkdir(parents=True, exist_ok=True)
            staging.replace(destination)
            executable = destination / executable.relative_to(staging)
            desktop = self._desktop(name, executable, destination)
            app = InstalledApp(name, version, str(source), suffix, str(destination), str(executable), str(desktop), repository)
            self.store.save(app)
            self.log("Installation complete.")
            return app
        except Exception:
            shutil.rmtree(staging, ignore_errors=True)
            raise

    def _prepare_payload(self, source: Path, suffix: str, payload: Path) -> Path:
        if suffix == ".appimage":
            target = payload / source.name
            shutil.copy2(source, target); target.chmod(target.stat().st_mode | 0o111)
            ok, reason = verify_arm64(target)
            if not ok: raise InstallError(reason)
            return target
        if suffix == ".zip":
            with zipfile.ZipFile(source) as archive: archive.extractall(payload)
        elif suffix.startswith(".tar"):
            with tarfile.open(source) as archive: archive.extractall(payload, filter="data")
        else:
            raise InstallError(f"Unsupported format: {suffix}")
        candidates = [p for p in payload.rglob("*") if p.is_file() and os.access(p, os.X_OK) and elf_architecture(p) == "aarch64"]
        if not candidates:
            raise InstallError("No executable AArch64 ELF found in archive")
        if len(candidates) > 1:
            named = [p for p in candidates if self._name(p) in p.name.lower()]
            if len(named) == 1: return named[0]
            raise InstallError("Multiple ARM64 executables found; choose a main executable manually")
        return candidates[0]

    def _install_deb(self, source: Path, repository: str, version: str) -> InstalledApp:
        architecture = self._deb_field(source, "Architecture")
        if architecture != "arm64":
            raise InstallError(f"Incompatible Debian package architecture: {architecture or 'missing'}. This system requires arm64.")
        package = self._deb_field(source, "Package")
        package_version = self._deb_field(source, "Version") or version
        self._audit_dpkg()
        if os.geteuid() != 0:
            raise InstallError("Installing a .deb needs Debian administrator privileges. ArmStore will not invoke sudo without a controlling terminal or attempt an automatic repair. Start it from an authorized root/privileged session, then retry.")
        self.log("Installing Debian package with apt-get dependency resolution…")
        command = ["apt-get", "-y", "--no-install-recommends", "-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold", "install", str(source)]
        result = self._run(command, env=self._apt_environment())
        if result.returncode:
            raise InstallError(f"apt-get install failed (exit {result.returncode}).\n\nCommand: {' '.join(shlex.quote(part) for part in command)}\n\nPackage-manager output:\n{_command_output(result)}")
        verify = self._run(["dpkg-query", "-W", "-f=${db:Status-Status}", package])
        if verify.returncode or verify.stdout.strip() != "installed":
            raise InstallError(f"apt-get completed, but {package} is not marked installed.\n{_command_output(verify)}")
        desktop, executable = self._find_deb_launcher(package)
        startup = self._test_startup(executable)
        self.log(startup)
        app = InstalledApp(package, package_version, str(source), ".deb", "", executable, str(desktop) if desktop else "", repository)
        self.store.save(app)
        self.log("Debian package installation complete.")
        return app

    def _run(self, command: list[str], *, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(command, text=True, capture_output=True, check=False, env=env)

    def _deb_field(self, source: Path, field: str) -> str:
        result = self._run(["dpkg-deb", "--field", str(source), field])
        if result.returncode:
            raise InstallError(f"Cannot read Debian package metadata ({field}).\n{_command_output(result)}")
        return result.stdout.strip()

    def _audit_dpkg(self) -> None:
        audit = self._run(["dpkg", "--audit"])
        if audit.returncode:
            raise InstallError(f"dpkg --audit failed (exit {audit.returncode}).\n{_command_output(audit)}")
        if audit.stdout.strip():
            raise InstallError("The package manager has unfinished/broken package state. ArmStore will not repair it automatically.\n\n" + audit.stdout.strip())

    @staticmethod
    def _apt_environment() -> dict[str, str]:
        env = os.environ.copy()
        env.update({"DEBIAN_FRONTEND": "noninteractive", "DEBCONF_NONINTERACTIVE_SEEN": "true", "APT_LISTCHANGES_FRONTEND": "none", "NEEDRESTART_MODE": "a"})
        return env

    def _find_deb_launcher(self, package: str) -> tuple[Path | None, str]:
        listed = self._run(["dpkg-query", "-L", package])
        files = [Path(line) for line in listed.stdout.splitlines() if line] if not listed.returncode else []
        desktop = next((path for path in files if path.suffix == ".desktop" and path.is_file()), None)
        if desktop:
            self.log(f"XFCE launcher found: {desktop}")
            return desktop, self._desktop_exec(desktop)
        executable = next((path for path in files if path.is_file() and os.access(path, os.X_OK) and str(path).startswith(("/usr/bin/", "/usr/local/bin/"))), None)
        if not executable:
            self.log("Installed, but no desktop launcher or safe executable was found.")
            return None, ""
        desktop = self._desktop(package, executable, Path("/"))
        return desktop, str(executable)

    @staticmethod
    def _desktop_exec(desktop: Path) -> str:
        try:
            for line in desktop.read_text(errors="replace").splitlines():
                if line.startswith("Exec="):
                    return shlex.split(line[5:])[0]
        except (OSError, ValueError):
            pass
        return ""

    @staticmethod
    def _test_startup(executable: str) -> str:
        if not executable:
            return "Startup test skipped: no executable was identified."
        try:
            process = subprocess.Popen([executable], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
            try:
                code = process.wait(timeout=6)
                return "Startup test completed: application exited cleanly immediately." if code == 0 else f"Startup test failed (exit {code}): {(process.stderr.read() if process.stderr else '')[-2000:]}"
            except subprocess.TimeoutExpired:
                process.terminate()
                return "Startup test passed: application remained running for 6 seconds."
        except OSError as error:
            return f"Startup test could not run: {error}"

    def _desktop(self, name: str, executable: Path, root: Path) -> Path:
        self.launchers.mkdir(parents=True, exist_ok=True)
        icon = next(iter(root.rglob("*.png")), None)
        target = self.launchers / f"armstore-{name}.desktop"
        target.write_text("[Desktop Entry]\nType=Application\n" f"Name={name}\nExec={executable}\n" f"Icon={icon or 'application-x-executable'}\nTerminal=false\nCategories=Utility;\n")
        subprocess.run(["update-desktop-database", str(self.launchers)], capture_output=True, check=False)
        return target

    @staticmethod
    def _format(path: Path) -> str:
        name = path.name.lower()
        return next((x for x in (".tar.gz", ".tar.xz", ".tar.bz2", ".appimage", ".deb", ".zip") if name.endswith(x)), "")

    @staticmethod
    def _name(path: Path) -> str:
        name = path.name
        for suffix in (".tar.gz", ".tar.xz", ".tar.bz2", ".appimage", ".deb", ".zip"):
            if name.lower().endswith(suffix): return name[:-len(suffix)].lower().replace("_", "-").replace(" ", "-")
        return path.stem.lower()
