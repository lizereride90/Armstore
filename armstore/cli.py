from __future__ import annotations
import argparse
import shutil
import subprocess
from pathlib import Path
from .environment import detect_environment
from .github import search
from .installer import Installer
from .store import Store

def main() -> None:
    parser = argparse.ArgumentParser(prog="armstore", description="ARM64 Linux App Store")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("environment")
    find = sub.add_parser("search"); find.add_argument("query")
    install = sub.add_parser("install"); install.add_argument("target")
    sub.add_parser("list")
    remove = sub.add_parser("uninstall"); remove.add_argument("name")
    args = parser.parse_args()
    if args.command == "environment":
        for key, value in detect_environment().__dict__.items(): print(f"{key}: {value}")
    elif args.command == "search":
        assets = search(args.query)
        if not assets: print("No compatible ARM64 Linux release found.")
        for asset in assets: print(f"{asset.repository} {asset.release} | {asset.name}")
    elif args.command == "install":
        target = Path(args.target); engine = Installer(print)
        if target.exists(): app = engine.install_file(target)
        else:
            assets = search(args.target)
            if not assets: raise SystemExit("No compatible ARM64 Linux release found.")
            app = engine.install_asset(assets[0])
        print(f"Installed {app.name}")
    elif args.command == "list":
        for app in Store().list(): print(f"{app.name}\t{app.version}\t{app.kind}")
    else:
        app = Store().remove(args.name)
        if not app: raise SystemExit("Not installed")
        if app.desktop_file: Path(app.desktop_file).unlink(missing_ok=True)
        if app.path: shutil.rmtree(app.path, ignore_errors=True)
        if app.kind == ".deb": subprocess.run(["apt", "remove", "-y", args.name], check=False)
        print(f"Removed {app.name}")

if __name__ == "__main__":
    main()
