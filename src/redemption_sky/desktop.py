"""Everything that touches GNOME: which wallpaper is set, setting it, and giving it back."""
from __future__ import annotations

import io
import logging
from pathlib import Path

from . import APP, store

log = logging.getLogger(APP)
BACKGROUND, LOCK = "org.gnome.desktop.background", "org.gnome.desktop.screensaver"
KEYS = [(BACKGROUND, "picture-uri"), (BACKGROUND, "picture-uri-dark"), (LOCK, "picture-uri"),
        (BACKGROUND, "picture-options"), (LOCK, "picture-options")]
FALLBACK_SIZE = (2560, 1080)
KEEP = 2  # the shell may still be fading out the previous picture


class GSettings:
    """Thin wrapper so tests can swap it for a dictionary."""

    def __init__(self):
        import gi
        gi.require_version("Gio", "2.0")
        from gi.repository import Gio
        self._gio, self._open = Gio, {}

    def _at(self, schema):
        if schema not in self._open:
            self._open[schema] = self._gio.Settings.new(schema)
        return self._open[schema]

    def get(self, schema, key):
        # Other programs may have changed it: let pending notices in first.
        from gi.repository import GLib
        while GLib.MainContext.default().iteration(False):
            pass
        return self._at(schema).get_string(key)

    def set(self, schema, key, value):
        if not self._at(schema).set_string(key, value):
            raise RuntimeError(f"GNOME did not accept {schema} {key}")

    def flush(self):
        self._gio.Settings.sync()


def screen_size() -> tuple[int, int]:
    """Pixels of the largest monitor, asked to GNOME."""
    try:
        from gi.repository import Gio
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        reply = bus.call_sync("org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig", "org.gnome.Mutter.DisplayConfig",
                              "GetCurrentState", None, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()
        sizes = [(m[1], m[2]) for _, modes, _ in reply[1] for m in modes if m[6].get("is-current")]
        w, h = max(sizes, key=lambda s: s[0] * s[1])
        return (w, h) if 640 <= w <= 7680 and 480 <= h <= 4320 else FALLBACK_SIZE
    except Exception as e:  # no GNOME, remote session, unknown layout
        log.info("screen size unknown (%s), using %dx%d", type(e).__name__, *FALLBACK_SIZE)
        return FALLBACK_SIZE


class Wallpaper:
    def __init__(self, settings=None):
        self.settings = settings or GSettings()
        self.dir = store.picture_dir()

    def _is_ours(self, uri: str) -> bool:
        return uri.startswith(f"{self.dir.as_uri()}/sky-")

    def ours(self) -> bool:
        """True while the desktop still shows a picture we made."""
        return self._is_ours(self.settings.get(BACKGROUND, "picture-uri")) and self._is_ours(self.settings.get(BACKGROUND, "picture-uri-dark"))

    def snapshot(self) -> list:
        return [[s, k, self.settings.get(s, k)] for s, k in KEYS]

    def restore(self, saved: list) -> None:
        for row in saved:
            if isinstance(row, list) and len(row) == 3 and (row[0], row[1]) in KEYS:
                self.settings.set(*row)
        self.settings.flush()

    def show(self, image, stamp: str) -> Path:
        from PIL import Image
        buffer = io.BytesIO()
        Image.fromarray(image).save(buffer, "JPEG", quality=94, subsampling=0)
        path = self.dir / f"sky-{stamp}.jpg"
        store.write_atomic(path, buffer.getvalue())
        uri = path.as_uri()
        for schema, key in KEYS[:3]:
            self.settings.set(schema, key, uri)
        for schema, key in KEYS[3:]:
            if self.settings.get(schema, key) != "zoom":
                self.settings.set(schema, key, "zoom")
        self.settings.flush()
        old = sorted(self.dir.glob("sky-*.jpg"), key=lambda p: p.stat().st_mtime)
        for extra in [p for p in old if p != path][:-(KEEP - 1)]:
            extra.unlink(missing_ok=True)
        return path
