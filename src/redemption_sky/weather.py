"""Current weather from Open-Meteo (free, no key, non-commercial; data CC BY 4.0).

Only the approximate location (two decimals, about 1 km) leaves the computer.
Any failure keeps the last known weather for two hours and then fades to a clear sky.
"""
from __future__ import annotations

import json
import logging
import math
import time
import urllib.request

from . import APP, __version__
from .scene import Place, Weather, clip

log = logging.getLogger(APP)
URL = "https://api.open-meteo.com/v1/forecast"
FIELDS = "cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,weather_code,precipitation"
EVERY, RETRY, STALE = 30 * 60, (60, 300, 900, 1800), 2 * 3600
SETTLE = 12 * 60  # seconds to drift most of the way to a new weather
MAX_REPLY = 100_000
PRESETS = {"clear": Weather(), "cloudy": Weather(cover=.4), "overcast": Weather(overcast=1, mist=.25), "drizzle": Weather(overcast=1, mist=.75)}


class WeatherError(Exception):
    """The reply did not arrive or did not make sense."""


def _percent(data: dict, key: str) -> float:
    v = data.get(key)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 100:
        raise WeatherError(f"bad value for {key}: {v!r}")
    return v / 100


def interpret(current: dict) -> Weather:
    """Open-Meteo's numbers to what the scene understands."""
    low, mid, high = (_percent(current, f"cloud_cover_{k}") for k in ("low", "mid", "high"))
    _percent(current, "cloud_cover")
    code = current.get("weather_code")
    if isinstance(code, bool) or not isinstance(code, (int, float)) or not 0 <= code <= 99:
        raise WeatherError(f"bad weather code: {code!r}")
    # High clouds are thin veils: they count for a third.
    amount = 1 - (1 - low) * (1 - .85 * mid) * (1 - .35 * high)
    t = clip((amount - .72) / .22)
    overcast = t * t * (3 - 2 * t)
    if code in (45, 48):  # fog
        mist = .9
    elif code >= 51:  # drizzle, rain, snow, storm
        mist = .75
        overcast = max(overcast, .85)
    else:
        mist = .3 * overcast
    return Weather(cover=clip(amount * .75, 0, .6), overcast=overcast, mist=mist)


def fetch(place: Place, timeout: float = 8, opener=urllib.request.urlopen) -> Weather:
    url = f"{URL}?latitude={place.latitude:.2f}&longitude={place.longitude:.2f}&current={FIELDS}"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": f"{APP}/{__version__}"})
        with opener(request, timeout=timeout) as reply:
            data = json.loads(reply.read(MAX_REPLY))
        return interpret(data["current"])
    except WeatherError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
        raise WeatherError(f"{type(e).__name__}: {e}") from e


class Station:
    """Asks for the weather only when due and moves towards it slowly, so the sky never jumps."""

    def __init__(self, fetcher=fetch, clock=time.time):
        self._fetch, self._clock = fetcher, clock
        self._target, self._shown = Weather(), None
        self._next = self._good = self._moved = 0.0
        self._fails = 0
        self.source = "none yet"

    def _refresh(self, place: Place, now: float) -> None:
        if self._next - now > EVERY + 60:  # the clock was moved back
            self._next = 0
        if now < self._next:
            return
        try:
            self._target = self._fetch(place)
            self._good, self._fails, self._next, self.source = now, 0, now + EVERY, "Open-Meteo"
        except WeatherError as e:
            self._next = now + RETRY[min(self._fails, len(RETRY) - 1)]
            self._fails += 1
            log.warning("no weather (%s), next try in %d s", e, self._next - now)
        if self._fails and not 0 <= now - self._good < STALE:
            self._target, self.source = Weather(), "offline, clear sky"

    def current(self, place: Place) -> Weather:
        now = self._clock()
        self._refresh(place, now)
        gap = now - self._moved
        if self._shown is None or gap > 3600 or gap < 0:  # first image, or back from sleep
            self._shown = self._target
        else:
            k = 1 - math.exp(-gap / SETTLE)
            mix = lambda a, b: a + (b - a) * k
            s, t = self._shown, self._target
            self._shown = Weather(mix(s.cover, t.cover), mix(s.overcast, t.overcast), mix(s.mist, t.mist))
        self._moved = now
        return self._shown
