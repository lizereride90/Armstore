from __future__ import annotations

import json
from pathlib import Path

from .models import InstalledApp


class Store:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path.home() / ".local/share/arm64-app-store"
        self.database = self.root / "installed.json"

    def list(self) -> list[InstalledApp]:
        try:
            return [InstalledApp(**row) for row in json.loads(self.database.read_text())]
        except (OSError, json.JSONDecodeError, TypeError):
            return []

    def save(self, app: InstalledApp) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        apps = [item for item in self.list() if item.name.casefold() != app.name.casefold()]
        apps.append(app)
        self.database.write_text(json.dumps([item.to_dict() for item in apps], indent=2) + "\n")

    def remove(self, name: str) -> InstalledApp | None:
        apps = self.list()
        selected = next((item for item in apps if item.name.casefold() == name.casefold()), None)
        if selected is not None:
            self.database.write_text(json.dumps([item.to_dict() for item in apps if item != selected], indent=2) + "\n")
        return selected
