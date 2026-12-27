"""Approved colours by sun altitude. Interpolated in Oklab so nothing turns gray on the way.

Each key: sun altitude, eight sky colours (zenith to horizon), five land colours (far to near).
No green anywhere, by design.
"""
from __future__ import annotations

import numpy as np

STOPS = np.array([0, .16, .32, .48, .64, .8, .96, 1.02]) * 880
_NIGHT = (-17, "160F3C 1E1549 281C58 342466 432E76 563B86 6D4C96 73509A", "513A7C 3E2B66 2C1D4D 1B1135 0C0719")
_DAY = [
    (22, "75639F 8C77AC A88FB6 C5A8BE DDBCC0 F0CCBC FADAB6 FCDFB6", "D69D9F B57B90 885779 583759 35203E"),
    (60, "8474B4 9A89BE B3A1C8 CBB7D0 DEC8D2 EED6CF F7E2CB F9E7CB", "CCA2B2 A67D9F 7A5B88 50396A 322346"),
]
_EVENING = [
    _NIGHT,
    (-9, "130A2E 1B0E3A 271348 371956 4F2061 712A66 983E64 A44663", "74305A 57224C 39163B 210C29 0C0513"),
    (-3.5, "120422 1A062C 290A37 430F40 6E1846 A82A4A DA5049 E66550", "AC3D4A 882C46 561938 2C0926 120410"),
    (3.4, "160526 220733 390B3A 601140 9B2343 DD4748 F17850 FB8454", "D95D4C B23A4B 701F3D 380C2B 160410"),
    (9, "4A2560 65306A 85406F AC5674 D27378 EE9478 FBBA82 FFC78A", "E08470 BE6068 8A425C 542645 280F26"),
    *_DAY,
]
_MORNING = [
    _NIGHT,
    (-9, "130C32 1A113F 261850 362062 4B2A70 69397B 8E4E81 9A5782", "68396B 4F2B5C 361D48 1F1130 0D0719"),
    (-3.5, "170A30 231140 381B53 582A62 85406D B65C75 DE8080 EA9184", "A9566B 86405F 58294E 30173A 150A1F"),
    (3.4, "33204F 493061 663F73 8D527F B56B86 D98C8C F4B598 FBC4A0", "CE7E80 A85F72 754161 43264A 201028"),
    (9, "5A4683 745A97 9472A3 B58CAD D4A7B2 EBC0B4 F8D5B8 FBDCBA", "D2989B AF778D 80577B 523A5E 2F1C3E"),
    *_DAY,
]
_M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]])
_M2 = np.array([[.2104542553, .793617785, -.0040720468], [1.9779984951, -2.428592205, .4505937099], [.0259040371, .0782717662, -.808675766]])
_M1I, _M2I = np.linalg.inv(_M1), np.linalg.inv(_M2)


def lab(colour) -> np.ndarray:
    """sRGB hex string or 0..1 array to Oklab."""
    if isinstance(colour, str):
        colour = [int(colour[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = np.asarray(colour, float)
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    return np.cbrt(c @ _M1.T) @ _M2.T


def rgb(value: np.ndarray) -> np.ndarray:
    c = np.clip(((value @ _M2I.T) ** 3) @ _M1I.T, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)


def blend(a: str, b: str, t: float) -> np.ndarray:
    return rgb(lab(a) * (1 - t) + lab(b) * t)


def _table(keys):
    row = lambda s: np.array([lab(h) for h in s.split()])
    return np.array([k[0] for k in keys], float), np.array([np.vstack([row(k[1]), row(k[2])]) for k in keys])


_TABLES = _table(_MORNING), _table(_EVENING)


def _at(table, altitude: float) -> np.ndarray:
    alts, vals = table
    a = min(max(altitude, alts[0]), alts[-1])
    i = min(int(np.searchsorted(alts, a, "right")) - 1, len(alts) - 2)
    t = (a - alts[i]) / (alts[i + 1] - alts[i])
    return vals[i] * (1 - t) + vals[i + 1] * t


def at(altitude: float, evening: float) -> tuple[np.ndarray, np.ndarray]:
    """(sky, land) in Oklab. `evening` goes from 0 (morning) to 1."""
    v = _at(_TABLES[0], altitude) * (1 - evening) + _at(_TABLES[1], altitude) * evening
    return v[:8], v[8:]
