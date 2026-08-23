from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Environment:
    architecture: str
    os_name: str
    distribution: str
    version: str
    desktop: str
    container: bool
    root: bool
    ram_mib: int | None
    storage_mib: int | None
    commands: dict[str, bool]


@dataclass(frozen=True)
class ReleaseAsset:
    name: str
    url: str
    size: int
    content_type: str = ""
    release: str = ""
    repository: str = ""

    @property
    def suffix(self) -> str:
        lower = self.name.lower()
        for ext in (".tar.gz", ".tar.xz", ".tar.bz2", ".appimage", ".deb", ".zip"):
            if lower.endswith(ext):
                return ext
        return Path(lower).suffix


@dataclass
class InstalledApp:
    name: str
    version: str
    source: str
    kind: str
    path: str
    executable: str = ""
    desktop_file: str = ""
    repository: str = ""

    def to_dict(self) -> dict[str, str]:
        return asdict(self)
