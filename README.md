# ARM64 App Store

A lightweight GTK/Python native-release installer for ARM64 Debian 13 systems inside Android PRoot containers. It does not use Flatpak, Snap, bubblewrap, systemd, or privileged namespaces.

## Install and run

Run `python3 -m pip install --user .` in this folder, then use `armstore environment`, `armstore search LibreSprite`, or launch `armstore-gui` from XFCE.

The engine searches GitHub releases, filters likely ARM64/Linux `.deb`, AppImage, tarball, and zip assets, downloads them, then checks ELF files with `file`. Archives are extracted into `~/.local/share/arm64-app-store/apps`; launchers are written to `~/.local/share/applications`. Debian packages use `apt install` for dependency resolution and may require administrator permission.

GitHub is rate-limited without authentication. Set `ARMSTORE_GITHUB_TOKEN` yourself if needed; no token is stored or hardcoded. Downloads are untrusted: an available publisher checksum should be verified manually in this initial release. AppImages may need extraction on systems without FUSE.

## Limitations

Only known compatible AArch64 ELF binaries are installed. Multiple archive executables intentionally stop installation rather than guessing. The environment screen exposes PRoot, memory, storage, and command availability to help assess performance.
