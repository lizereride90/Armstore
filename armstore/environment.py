from __future__ import annotations

import os
import platform
import re
import shutil
from pathlib import Path

from .models import Environment


def _os_release() -> dict[str, str]:
    result: dict[str, str] = {}
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if "=" in line:
                key, value = line.split("=", 1)
                result[key] = value.strip().strip('"')
    except OSError:
        pass
    return result


def _memory_mib() -> int | None:
    try:
        match = re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text())
        return int(match.group(1)) // 1024 if match else None
    except OSError:
        return None


def detect_environment() -> Environment:
    release = _os_release()
    arch = platform.machine().lower()
    aliases = {"arm64": "aarch64", "armv8l": "aarch64"}
    arch = aliases.get(arch, arch)
    commands = {name: shutil.which(name) is not None for name in (
        "dpkg", "apt", "tar", "unzip", "curl", "wget", "file", "ldd", "readelf",
        "desktop-file-install", "update-desktop-database",
    )}
    container_markers = (Path("/etc/proot.version").exists(), bool(os.environ.get("PROOT_LOADER")),
                         "proot" in platform.release().lower(), Path("/.dockerenv").exists())
    try:
        storage = shutil.disk_usage(Path.home()).free // (1024 * 1024)
    except OSError:
        storage = None
    return Environment(
        architecture=arch, os_name=platform.system(), distribution=release.get("NAME", "Unknown"),
        version=release.get("VERSION_ID", "Unknown"), desktop=os.environ.get("XDG_CURRENT_DESKTOP", "Unknown"),
        container=any(container_markers), root=os.geteuid() == 0, ram_mib=_memory_mib(), storage_mib=storage,
        commands=commands,
    )
