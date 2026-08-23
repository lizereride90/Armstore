from armstore.compatibility import likely_arm64_linux

def test_accepts_arm64_linux_archive() -> None:
    assert likely_arm64_linux("LibreSprite-linux-aarch64.tar.gz")

def test_rejects_x86_despite_linux() -> None:
    assert not likely_arm64_linux("LibreSprite-linux-x86_64.AppImage")
