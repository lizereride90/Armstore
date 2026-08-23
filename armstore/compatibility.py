from __future__ import annotations

import subprocess
from pathlib import Path

from .models import ReleaseAsset

ARM64_MARKERS = ("arm64", "aarch64", "armv8", "linux-arm64", "linux-aarch64")
REJECT_MARKERS = ("x86_64", "x86-64", "amd64", "i386", "i686", "win32", "windows", "darwin", "macos")
SUPPORTED = (".deb", ".appimage", ".tar.gz", ".tar.xz", ".tar.bz2", ".zip")


def likely_arm64_linux(name: str) -> bool:
    value = name.lower()
    return any(x in value for x in ARM64_MARKERS) and not any(x in value for x in REJECT_MARKERS) and value.endswith(SUPPORTED)


def compatible_asset(asset: ReleaseAsset) -> bool:
    return likely_arm64_linux(asset.name)


def elf_architecture(path: Path) -> str | None:
    try:
        result = subprocess.run(["file", "-b", str(path)], text=True, capture_output=True, timeout=15, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return None
    text = result.stdout.lower()
    if "elf" not in text:
        return None
    return "aarch64" if "aarch64" in text or "arm aarch64" in text else "other"


def verify_arm64(path: Path) -> tuple[bool, str]:
    arch = elf_architecture(path)
    if arch == "aarch64":
        return True, "AArch64 ELF verified"
    if arch == "other":
        return False, "ELF is not AArch64"
    # Debian packages and archives need inspection after extraction.
    return True, "Container format requires inspection after extraction"
