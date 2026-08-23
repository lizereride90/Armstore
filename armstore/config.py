from __future__ import annotations

import json
from pathlib import Path

DEFAULTS = {"github_token_env": "ARMSTORE_GITHUB_TOKEN", "startup_test_seconds": 8, "keep_downloads": False}

def config_path() -> Path:
    return Path.home() / ".config/arm64-app-store/config.json"

def load() -> dict[str, object]:
    try:
        return DEFAULTS | json.loads(config_path().read_text())
    except (OSError, json.JSONDecodeError):
        return DEFAULTS.copy()

def save(config: dict[str, object]) -> None:
    path = config_path(); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(DEFAULTS | config, indent=2) + "\n")
