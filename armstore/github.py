from __future__ import annotations

import json
import os
from urllib.parse import quote
from urllib.request import Request, urlopen

from .compatibility import compatible_asset
from .models import ReleaseAsset

API = "https://api.github.com"


def _get(path: str) -> object:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "ARM64-App-Store/0.1"}
    if token := os.environ.get("ARMSTORE_GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    request = Request(API + path, headers=headers)
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def search(query: str) -> list[ReleaseAsset]:
    """Find latest release assets from matching GitHub repositories; never fabricate results."""
    repos = _get("/search/repositories?q=" + quote(query) + "&sort=stars&order=desc&per_page=10")
    assets: list[ReleaseAsset] = []
    for repo in repos.get("items", []):
        try:
            release = _get(f"/repos/{repo['full_name']}/releases/latest")
        except Exception:
            continue
        for item in release.get("assets", []):
            asset = ReleaseAsset(item["name"], item["browser_download_url"], item.get("size", 0),
                                 item.get("content_type", ""), release.get("tag_name", ""), repo["full_name"])
            if compatible_asset(asset):
                assets.append(asset)
    return assets
