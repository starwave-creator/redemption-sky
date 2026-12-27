"""Settings and state on disk. Every write is atomic: a power cut never leaves half a file."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from . import APP
from .scene import Place


def _home(var: str, default: str) -> Path:
    value = os.environ.get(var, "")
    return (Path(value) if value.startswith("/") else Path.home() / default) / APP


def config_file() -> Path:
    return _home("XDG_CONFIG_HOME", ".config") / "config.json"


def state_file() -> Path:
    return _home("XDG_STATE_HOME", ".local/state") / "state.json"


def picture_dir() -> Path:
    return _home("XDG_DATA_HOME", ".local/share")


def write_atomic(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def read(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def write(path: Path, data: dict) -> None:
    write_atomic(path, (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode())


def make_place(name: str, latitude: float, longitude: float) -> Place:
    latitude, longitude = float(latitude), float(longitude)
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("latitude goes from -90 to 90 and longitude from -180 to 180")
    return Place(str(name)[:80], latitude, longitude)


def load_place() -> Place:
    c = read(config_file())
    try:
        return make_place(c["name"], c["latitude"], c["longitude"])
    except (KeyError, TypeError, ValueError):
        return Place()


def save_place(place: Place) -> None:
    write(config_file(), {"name": place.name, "latitude": place.latitude, "longitude": place.longitude})
