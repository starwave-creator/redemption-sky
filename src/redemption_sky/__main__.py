"""Command line: redemption-sky on | off | status | location | preview."""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path

from . import APP, __version__, astro, store
from .scene import render
from .weather import PRESETS, WeatherError, fetch

UNIT = f"{APP}.service"


def systemctl(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True)


def turn_on(wallpaper=None, control=systemctl) -> int:
    from .desktop import Wallpaper
    wallpaper = wallpaper or Wallpaper()
    state = store.read(store.state_file())
    original = state.get("original") if state.get("enabled") or wallpaper.ours() else None
    if original is None:
        original = wallpaper.snapshot()
    store.write(store.state_file(), {"enabled": True, "shown": False, "original": original})
    r = control("enable", UNIT)
    r = r if r.returncode else control("restart", UNIT)
    if r.returncode:
        control("disable", UNIT)
        store.write(store.state_file(), {"enabled": False})
        print(f"Could not start: {r.stderr.strip()}", file=sys.stderr)
        return 1
    print("Redemption Sky is on. It starts by itself every time you log in.")
    return 0


def turn_off(wallpaper=None, control=systemctl) -> int:
    from .desktop import Wallpaper
    wallpaper = wallpaper or Wallpaper()
    control("disable", "--now", UNIT)
    state = store.read(store.state_file())
    if state.get("original") and wallpaper.ours():
        wallpaper.restore(state["original"])
        print("Redemption Sky is off. Your previous wallpaper is back.")
    else:
        print("Redemption Sky is off.")
    store.write(store.state_file(), {"enabled": False})
    return 0


def status() -> int:
    place = store.load_place()
    on = bool(store.read(store.state_file()).get("enabled"))
    active = systemctl("is-active", UNIT).stdout.strip() == "active"
    sky = astro.observe(dt.datetime.now(dt.timezone.utc), place.latitude, place.longitude)
    print(f"Redemption Sky {__version__}: {'on' if on and active else 'on, but the service is not running' if on else 'off'}")
    print(f"Place    {place.name} ({place.latitude:.2f}, {place.longitude:.2f})")
    print(f"Sun      {sky.sun.altitude:+.1f} degrees")
    print(f"Moon     {sky.moon.altitude:+.1f} degrees, {sky.moon_phase:.0%} lit")
    try:
        w = fetch(place)
        print(f"Weather  clouds {w.cover / .6:.0%}, overcast {w.overcast:.0%}, mist {w.mist:.0%} (Open-Meteo)")
    except WeatherError as e:
        print(f"Weather  not available, clear sky ({e})")
    last = sorted(store.picture_dir().glob("sky-*.jpg"), key=lambda p: p.stat().st_mtime)
    if last:
        print(f"Picture  {dt.datetime.fromtimestamp(last[-1].stat().st_mtime):%H:%M:%S}  {last[-1]}")
    return 0 if active or not on else 1


def set_location(a) -> int:
    if a.latitude is None:
        p = store.load_place()
        print(f"{p.name} ({p.latitude}, {p.longitude})")
        return 0
    if a.longitude is None:
        print("Give both latitude and longitude.", file=sys.stderr)
        return 2
    try:
        place = store.make_place(a.name or "My city", a.latitude, a.longitude)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    store.save_place(place)
    systemctl("try-restart", UNIT)
    print(f"Place set to {place.name}.")
    return 0


def preview(a) -> int:
    from PIL import Image
    try:
        when = (dt.datetime.fromisoformat(a.at) if a.at else dt.datetime.now()).astimezone()
        w, h = (int(v) for v in a.size.lower().split("x"))
        image = render(when, store.load_place(), PRESETS[a.weather], (w, h))
    except ValueError as e:
        print(f"Not understood: {e}", file=sys.stderr)
        return 2
    Image.fromarray(image).save(a.output)
    print(Path(a.output).resolve())
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog=APP, description="A wallpaper that follows the real sun, moon, stars and weather.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("on", help="turn it on, now and at every login")
    sub.add_parser("off", help="turn it off and bring your previous wallpaper back")
    sub.add_parser("status", help="what it is doing right now")
    loc = sub.add_parser("location", help="see or change the place, for example: location -12.05 -77.04 --name Lima")
    loc.add_argument("latitude", type=float, nargs="?")
    loc.add_argument("longitude", type=float, nargs="?")
    loc.add_argument("--name")
    pre = sub.add_parser("preview", help="save a picture of any moment without changing the desktop")
    pre.add_argument("--at", help='local time, for example "2026-12-27 18:15"; default: now')
    pre.add_argument("--weather", choices=PRESETS, default="clear")
    pre.add_argument("--size", default="2560x1080")
    pre.add_argument("--output", "-o", default="redemption-sky.png")
    sub.add_parser("run", help="the background service (systemd uses it)")
    a = p.parse_args(argv)
    if a.command == "run":
        from .service import main as serve
        serve()
        return 0
    return {"on": turn_on, "off": turn_off, "status": status}[a.command]() if a.command in ("on", "off", "status") else {"location": set_location, "preview": preview}[a.command](a)


if __name__ == "__main__":
    sys.exit(main())
