import datetime as dt
import json
import math
import unittest
from pathlib import Path

from redemption_sky.astro import observe

ROWS = json.loads((Path(__file__).parent / "fixtures/ephem.json").read_text())
sep = lambda a1, z1, a2, z2: math.degrees(math.acos(min(1, max(-1, math.sin(math.radians(a1)) * math.sin(math.radians(a2))
      + math.cos(math.radians(a1)) * math.cos(math.radians(a2)) * math.cos(math.radians(z1 - z2))))))


class AgainstEphem(unittest.TestCase):
    """600 moments in five places, one year, against an independent library."""

    def test_positions(self):
        sun = moon = phase = 0
        for t, lat, lon, sa, sz, ma, mz, ph, wax in ROWS:
            k = observe(dt.datetime.fromisoformat(t).replace(tzinfo=dt.timezone.utc), lat, lon)
            sun = max(sun, sep(k.sun.altitude, k.sun.azimuth, sa, sz))
            moon = max(moon, sep(k.moon.altitude, k.moon.azimuth, ma, mz))
            phase = max(phase, abs(k.moon_phase - ph))
            if .02 < ph < .98:
                self.assertEqual(k.moon_waxing, wax, t)
        print(f"\n  largest error: sun {sun:.3f} deg, moon {moon:.3f} deg, phase {phase:.4f}")
        self.assertLess(sun, .05)
        self.assertLess(moon, .8)
        self.assertLess(phase, .01)

    def test_needs_time_zone(self):
        with self.assertRaises(ValueError):
            observe(dt.datetime(2026, 1, 1), 0, 0)
