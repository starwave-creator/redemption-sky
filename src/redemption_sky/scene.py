"""Turns a moment and a weather into the picture. Knows nothing about GNOME or the network."""
from __future__ import annotations

import ctypes as C
import datetime as dt
import math
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import astro, palette
from .palette import blend, lab, rgb

DATA = Path(__file__).parent / "data"
_LIB_PLACES = (os.environ.get("REDEMPTION_SKY_LIB"), Path(__file__).parent / "librender.so",
               "/usr/lib/redemption-sky/librender.so")
FLOAT_P = C.POINTER(C.c_float)
CLOUD_EPOCH = dt.datetime(2026, 12, 27, 23, 15, tzinfo=dt.timezone.utc)
CLOUD_LOOP = 200_000  # minutes; keeps numbers small enough for the renderer
APPROVED_SUN = 3.4  # sun altitude in the wallpaper Diego approved


@dataclass(frozen=True)
class Weather:
    cover: float = 0.0  # loose clouds
    overcast: float = 0.0  # closed sky
    mist: float = 0.0  # fog, drizzle or rain


@dataclass(frozen=True)
class Place:
    name: str = "Lima"
    latitude: float = -12.05
    longitude: float = -77.04


def _fields():
    one, three = C.c_float, C.c_float * 3
    order = ("sx sy sr sunA glowA wideA|sunT sunB glow|mx my mr moonA phase limb|moonC|"
             "cover overcast mist drift streakDrift seed|cHi cMid cLo streak fog|streakA grain")
    for i, group in enumerate(order.split("|")):
        for name in group.split():
            yield name, three if i % 2 else one


class Scene(C.Structure):  # must match struct P in native/render.c
    _fields_ = list(_fields())


def clip(v: float, a: float = 0.0, b: float = 1.0) -> float:
    return min(max(v, a), b)


_lib = _ridges = _catalog = None


def _load() -> None:
    global _lib, _ridges, _catalog
    if _lib is None:
        path = next((p for p in _LIB_PLACES if p and Path(p).exists()), None)
        if path is None:
            raise RuntimeError("renderer library not found; run 'make' first")
        _ridges = np.fromfile(DATA / "ridges.f32", "<f4")
        _catalog = np.fromfile(DATA / "stars.f32", "<f4").reshape(-1, 4).astype(float)
        _lib = C.CDLL(str(path))
        _lib.render.restype = None
        _lib.render.argtypes = [C.c_int, C.c_int, FLOAT_P, FLOAT_P, FLOAT_P, FLOAT_P, C.c_int, C.POINTER(Scene), C.POINTER(C.c_uint8)]


def _stars(sky: astro.Sky, facing: float = 255, focal: float = 1229) -> np.ndarray:
    """Real stars looking west, stereographic projection: x, y, radius, r, g, b."""
    phi = sky.latitude
    ra, dec = np.radians(_catalog[:, 0]), np.radians(_catalog[:, 1])
    h = sky.sidereal - ra
    s_alt = np.sin(phi) * np.sin(dec) + np.cos(phi) * np.cos(dec) * np.cos(h)
    north = np.sin(dec) * np.cos(phi) - np.cos(dec) * np.sin(phi) * np.cos(h)
    east = -np.sin(h) * np.cos(dec)
    f = math.radians(facing)
    ahead, side = north * math.cos(f) + east * math.sin(f), east * math.cos(f) - north * math.sin(f)
    k = 2 * focal / (1 + np.maximum(ahead, -.9))
    x, y = 1280 + k * side, 880 - k * s_alt
    m = (s_alt > 0) & (ahead > -.2) & (x > -20) & (x < 2580) & (y > -900)
    mag, bv = _catalog[m, 2], _catalog[m, 3]
    haze = np.exp(-.10 / np.maximum(s_alt[m], .05))
    light = np.clip(1.25 * 10 ** (-.4 * (mag - 2) * .42), .22, 2.2) * haze
    tint = np.stack([np.interp(bv, [-.2, .6, 1.6], v) for v in ([.80, 1, 1], [.86, .95, .78], [1, .88, .60])], 1)
    return np.c_[x[m], y[m], np.clip(2.5 - .27 * mag, 1.15, 2.9), tint * light[:, None]]


def compose(when: dt.datetime, place: Place, weather: Weather, seed: float = 3.0, drift: float | None = None):
    """All the numbers the renderer needs for one moment."""
    sky_now = astro.observe(when, place.latitude, place.longitude)
    a, h = sky_now.sun.altitude, sky_now.sun.hour_angle
    evening = clip(.5 + math.sin(h) / .52)
    sky, land = palette.at(a, evening)
    colour_at = lambda y: np.array([np.interp(y, palette.STOPS, sky[:, k]) for k in range(3)])
    side = clip(math.sin(h) / .5, -1, 1)
    p = Scene()
    # Sun: real altitude; it crosses the screen from left to right.
    p.sx = 1280 + side * max(0, 512 - 22 * max(0, a - APPROVED_SUN) + 8 * max(0, APPROVED_SUN - a))
    p.sy, p.sr, p.sunA = 794 - (a - APPROVED_SUN) * 76, 232, 1
    low = clip((a + 7) / 7) * clip((26 - a) / 20)
    p.glowA = low * (1 - .25 * clip((a - 5) / 2))
    p.wideA = .10 * low + .22 * clip((a - 6) / 20)
    warm = clip((a - APPROVED_SUN) / 9)
    pair = lambda morning, late: rgb(lab(morning) * (1 - evening) + lab(late) * evening)
    p.sunT[:] = rgb(lab(pair("FFE6C0", "FFDC93")) * (1 - warm) + lab("FFF3DC") * warm)
    p.sunB[:] = rgb(lab(pair("FBC79C", "F6B76A")) * (1 - warm) + lab("FFE9C4") * warm)
    p.glow[:] = rgb(lab(pair("F49A8E", "F6544A")) * (1 - warm) + lab("FFE3BC") * warm)
    # Moon: real altitude and phase, same left-to-right path as the sun.
    moon = sky_now.moon
    mh, malt = moon.hour_angle, math.radians(moon.altitude)
    p.mx = 1280 + 1000 * math.sin(clip(mh, -math.pi / 2, math.pi / 2))
    p.my, p.mr, p.phase = 900 - 740 * math.sin(max(-.35, malt)), 58, sky_now.moon_phase
    p.limb = math.atan2(740 * math.sin(mh), 1000 * math.cos(mh)) + (0 if sky_now.moon_waxing else math.pi)
    p.moonA = (.86 * clip((2 - a) / 8) + .14 * clip((30 - a) / 30)) if moon.altitude > -6 else 0
    p.moonC[:] = rgb(lab("FBE9CF"))
    # Weather
    p.cover, p.overcast, p.mist, p.seed = clip(weather.cover), clip(weather.overcast), clip(weather.mist), seed
    p.drift = drift if drift is not None else 1.1 * (((when - CLOUD_EPOCH).total_seconds() / 60) % CLOUD_LOOP)
    # The three thin streaks cross the sun exactly at the approved moment, every day.
    h0 = astro.hour_angle_at(APPROVED_SUN, sky_now.sun.declination, sky_now.latitude)
    p.streakDrift = 1.1 * (h - (h0 if h0 is not None else math.pi / 2)) * 720 / math.pi
    day, night = clip((a + 4) / 20), clip((-a - 4) / 8)
    p.cHi[:] = rgb((colour_at(800) * (1 - day) + lab("FFE9DE") * day) * (1 - .35 * night) + colour_at(300) * .35 * night + np.array([.02 * (1 - night), 0, 0]))
    p.cMid[:] = rgb(colour_at(560) + np.array([.015, 0, 0]))
    p.cLo[:] = rgb(colour_at(330) - np.array([.01 + .02 * day, 0, 0]))
    p.streak[:] = rgb(colour_at(740) + np.array([.08 * day - .05, .012 * (1 - day) * (1 - night) + .02 * (1 - day), 0]))
    p.streakA = .95 - .75 * night
    p.fog[:] = rgb(colour_at(690) * .6 + colour_at(860) * .4 + np.array([.005, 0, 0]))
    if p.overcast > 0:  # rose and violet, never gray
        k = clip((a + 4) / 26)
        soft = lambda c, y: lab(c) * k * .9 + colour_at(y) * (1 - .9 * k)
        w = clip(p.overcast * 1.5)
        for name, c, y in (("cHi", "EBC6BC", 760), ("cMid", "B79FBE", 420), ("cLo", "9A84B0", 300), ("fog", "E3BFC0", 760),
                           ("sunT", "FBE3CF", 800), ("sunB", "FBE3CF", 800)):
            now = getattr(p, name)
            now[:] = rgb(lab(np.array(now[:])) * (1 - w) + soft(c, y) * w)
    p.grain = .075 - .03 * clip((a - APPROVED_SUN) / 15)
    lut = rgb(np.stack([np.interp(np.linspace(0, 1079, 1024), palette.STOPS, sky[:, k]) for k in range(3)], 1))
    ground = np.concatenate([rgb(land), rgb(land - np.array([.012 * clip((a - 3) / 10), 0, 0]))], 1)
    return p, lut, ground, sky_now


def render(when: dt.datetime, place: Place = Place(), weather: Weather = Weather(), size: tuple[int, int] = (2560, 1080),
           seed: float = 3.0, drift: float | None = None) -> np.ndarray:
    """RGB image (height, width, 3) of the sky at `when`."""
    w, h = size
    if not (320 <= w <= 15360 and 200 <= h <= 8640):
        raise ValueError(f"unsupported image size {w}x{h}")
    _load()
    p, lut, ground, sky_now = compose(when, place, weather, seed, drift)
    arrays = [np.ascontiguousarray(v, "<f4") for v in (lut, _ridges, ground, _stars(sky_now))]
    out = np.empty((h, w, 3), np.uint8)
    ptr = [v.ctypes.data_as(FLOAT_P) for v in arrays]
    _lib.render(w, h, *ptr, len(arrays[3]), C.byref(p), out.ctypes.data_as(C.POINTER(C.c_uint8)))
    return out
