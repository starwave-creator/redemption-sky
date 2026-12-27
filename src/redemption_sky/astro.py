"""Sun, moon and star positions. Plain formulas, no network and no big data files.

Low-precision series from the Astronomical Almanac: about 0.02 deg for the sun and
0.4 deg for the moon, far below what a wallpaper can show. Checked in tests/test_astro.py.
"""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass

J2000 = dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)
rad, deg = math.radians, math.degrees


def _sin(d: float) -> float:
    return math.sin(rad(d % 360))


@dataclass(frozen=True)
class Body:
    altitude: float  # degrees above the horizon
    azimuth: float  # degrees from north, clockwise
    hour_angle: float  # radians, -pi..pi; negative before crossing the meridian
    declination: float  # degrees


@dataclass(frozen=True)
class Sky:
    sun: Body
    moon: Body
    moon_phase: float  # lit fraction, 0..1
    moon_waxing: bool
    sidereal: float  # local sidereal time, radians
    latitude: float  # radians


def _place(lon: float, lat: float, eps: float, lst: float, phi: float, parallax: float = 0.0) -> Body:
    """Ecliptic position (radians) to what an observer sees."""
    ra = math.atan2(math.sin(lon) * math.cos(eps) - math.tan(lat) * math.sin(eps), math.cos(lon))
    dec = math.asin(math.sin(lat) * math.cos(eps) + math.cos(lat) * math.sin(eps) * math.sin(lon))
    h = (lst - ra + math.pi) % (2 * math.pi) - math.pi
    alt = math.asin(math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.cos(h))
    az = math.atan2(-math.sin(h) * math.cos(dec), math.sin(dec) * math.cos(phi) - math.cos(dec) * math.sin(phi) * math.cos(h))
    return Body(deg(alt) - parallax * math.cos(alt), deg(az) % 360, h, deg(dec))


def observe(when: dt.datetime, latitude: float, longitude: float) -> Sky:
    if when.tzinfo is None:
        raise ValueError("observe() needs a time with its time zone")
    d = (when - J2000).total_seconds() / 86400
    t = d / 36525
    eps = rad(23.439 - 0.0000004 * d)
    lst = rad((280.46061837 + 360.98564736629 * d + longitude) % 360)
    phi = rad(latitude)
    g = 357.529 + 0.98560028 * d
    sun_lon = 280.459 + 0.98564736 * d + 1.915 * _sin(g) + 0.020 * _sin(2 * g)
    moon_lon = (218.32 + 481267.881 * t + 6.29 * _sin(135.0 + 477198.87 * t) - 1.27 * _sin(259.3 - 413335.36 * t)
                + 0.66 * _sin(235.7 + 890534.22 * t) + 0.21 * _sin(269.9 + 954397.74 * t)
                - 0.19 * _sin(357.5 + 35999.05 * t) - 0.11 * _sin(186.5 + 966404.03 * t))
    moon_lat = (5.13 * _sin(93.3 + 483202.02 * t) + 0.28 * _sin(228.2 + 960400.89 * t)
                - 0.28 * _sin(318.3 + 6003.15 * t) - 0.17 * _sin(217.6 - 407332.21 * t))
    gap = rad((moon_lon - sun_lon) % 360)
    return Sky(sun=_place(rad(sun_lon % 360), 0.0, eps, lst, phi),
               moon=_place(rad(moon_lon % 360), rad(moon_lat), eps, lst, phi, parallax=0.95),
               moon_phase=(1 - math.cos(gap) * math.cos(rad(moon_lat))) / 2,
               moon_waxing=math.sin(gap) > 0, sidereal=lst, latitude=phi)


def hour_angle_at(altitude: float, declination: float, latitude: float) -> float | None:
    """Hour angle (radians, afternoon side) when a body is at `altitude`; None if it never is."""
    c = ((math.sin(rad(altitude)) - math.sin(latitude) * math.sin(rad(declination)))
         / (math.cos(latitude) * math.cos(rad(declination)) or 1e-9))
    return math.acos(c) if -1 <= c <= 1 else None
