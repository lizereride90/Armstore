from __future__ import annotations
import threading
from pathlib import Path
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk
from .environment import detect_environment
from .github import search
from .installer import Installer
from .models import ReleaseAsset
from .store import Store

class Window(Gtk.ApplicationWindow):
    def __init__(self, app: Gtk.Application) -> None:
        super().__init__(application=app, title="ARM64 App Store", default_width=720, default_height=520)
        self.set_border_width(18); layout = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10); self.add(layout)
        label = Gtk.Label(); label.set_markup("<big><b>ARM64 App Store</b></big> — native releases for Debian / PRoot"); label.set_xalign(0); layout.pack_start(label, False, False, 0)
        self.entry = Gtk.SearchEntry(placeholder_text="Search GitHub applications…"); self.entry.connect("activate", self.find); layout.pack_start(self.entry, False, False, 0)
        actions = Gtk.Box(spacing=8); layout.pack_start(actions, False, False, 0)
        for text, callback in (("Discover", self.find), ("+ Install Local File", self.local), ("Installed", self.installed), ("Environment", self.environment)):
            button = Gtk.Button(label=text); button.connect("clicked", callback); actions.pack_start(button, False, False, 0)
        self.status = Gtk.Label(label="Only ARM64/aarch64 Linux release assets are shown."); self.status.set_xalign(0); layout.pack_start(self.status, False, False, 0)
        self.listbox = Gtk.ListBox(); self.listbox.set_selection_mode(Gtk.SelectionMode.NONE); scroll = Gtk.ScrolledWindow(); scroll.add(self.listbox); layout.pack_start(scroll, True, True, 0)
    def clear(self) -> None:
        for child in self.listbox.get_children(): self.listbox.remove(child)
    def find(self, *_: object) -> None:
        query = self.entry.get_text().strip()
        if query:
            self.status.set_text("Searching GitHub releases…"); threading.Thread(target=self._find, args=(query,), daemon=True).start()
    def _find(self, query: str) -> None:
        try: GLib.idle_add(self.show, search(query))
        except Exception as error: GLib.idle_add(self.status.set_text, f"Search failed: {error}")
    def show(self, assets: list[ReleaseAsset]) -> bool:
        self.clear(); self.status.set_text(f"{len(assets)} compatible ARM64 release(s) found.")
        for asset in assets:
            row = Gtk.Box(spacing=12, margin=10); info = Gtk.Label(label=f"<b>{GLib.markup_escape_text(asset.name)}</b>\n{asset.repository} • {asset.release}\n✓ ARM64 • Linux • {asset.suffix}", use_markup=True, xalign=0); row.pack_start(info, True, True, 0)
            install = Gtk.Button(label="INSTALL"); install.connect("clicked", self.install, asset); row.pack_end(install, False, False, 0); self.listbox.add(row)
        self.listbox.show_all(); return False
    def install(self, _button: Gtk.Button, asset: ReleaseAsset) -> None:
        self.status.set_text("Downloading and verifying…"); threading.Thread(target=self._install, args=(asset,), daemon=True).start()
    def _install(self, asset: ReleaseAsset) -> None:
        try: app = Installer(lambda line: GLib.idle_add(self.status.set_text, line)).install_asset(asset); GLib.idle_add(self.status.set_text, f"Installed {app.name}.")
        except Exception as error: GLib.idle_add(self.status.set_text, f"Installation failed: {error}")
    def local(self, *_: object) -> None:
        dialog = Gtk.FileChooserDialog("Install local file", self, Gtk.FileChooserAction.OPEN, ("Cancel", Gtk.ResponseType.CANCEL, "Install", Gtk.ResponseType.ACCEPT))
        response = dialog.run(); filename = dialog.get_filename(); dialog.destroy()
        if response == Gtk.ResponseType.ACCEPT and filename:
            self.status.set_text("Verifying local file…")
            threading.Thread(target=self._install_local, args=(Path(filename),), daemon=True).start()
    def _install_local(self, path: Path) -> None:
        try: app = Installer(lambda line: GLib.idle_add(self.status.set_text, line)).install_file(path); GLib.idle_add(self.status.set_text, f"Installed {app.name}.")
        except Exception as error: GLib.idle_add(self.status.set_text, f"Installation failed: {error}")
    def installed(self, *_: object) -> None:
        self.clear(); apps = Store().list(); self.status.set_text(f"{len(apps)} installed app(s)."); [self.listbox.add(Gtk.Label(label=f"{app.name} • {app.version} • {app.kind}", xalign=0, margin=10)) for app in apps]; self.listbox.show_all()
    def environment(self, *_: object) -> None:
        self.clear(); env = detect_environment(); self.listbox.add(Gtk.Label(label=f"Architecture: {env.architecture}\nDistribution: {env.distribution} {env.version}\nDesktop: {env.desktop}\nPRoot/container: {env.container}\nRAM: {env.ram_mib} MiB\nFree storage: {env.storage_mib} MiB", xalign=0, margin=10)); self.listbox.show_all()
class App(Gtk.Application):
    def __init__(self) -> None: super().__init__(application_id="io.armstore.App")
    def do_activate(self) -> None:
        window = self.props.active_window or Window(self); window.show_all(); window.present()
def main() -> None: App().run(None)

if __name__ == "__main__":
    main()
