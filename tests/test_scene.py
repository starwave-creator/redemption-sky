import datetime as dt
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from redemption_sky.scene import Place, Weather, render

LIMA = dt.timezone(dt.timedelta(hours=-5))
SMALL = (640, 270)
FIX = Path(__file__).parent / "fixtures"


def shot(t, place=Place(), weather=Weather(), size=SMALL):
    return render(t, place, weather, size).astype(int)


class Look(unittest.TestCase):
    def test_matches_what_was_approved(self):
        for n, h, m in ((1, 2, 40), (2, 5, 58), (6, 18, 15), (7, 18, 52)):
            big = render(dt.datetime(2026, 12, 27, h, m, tzinfo=LIMA))
            now = np.asarray(Image.fromarray(big).resize(SMALL, Image.Resampling.BOX), int)
            self.assertLess(np.abs(now - np.asarray(Image.open(FIX / f"approved-{n}.png").convert("RGB"), int)).mean(), 1, f"moment {n}")

    def test_no_green_in_a_whole_year(self):
        """Green never leads, at any hour, any season, any weather."""
        for i in range(400):
            t = dt.datetime(2027, 1, 1, tzinfo=LIMA) + dt.timedelta(hours=i * 21.9)
            w = [Weather(), Weather(cover=.5), Weather(overcast=1, mist=.3), Weather(.3, .5, .8)][i % 4]
            a = shot(t, weather=w, size=(320, 200))
            self.assertLess((a[:, :, 1] - np.maximum(a[:, :, 0], a[:, :, 2])).max(), 6, t)

    def test_never_jumps(self):
        """Two images a minute apart look alike: noon, midnight, dawn, dusk and other latitudes."""
        worst = 0
        for place in (Place(), Place("Reykjavik", 64.1, -21.9), Place("Ushuaia", -54.8, -68.3)):
            for month in (6, 12):
                before = None
                for m in range(0, 1440):
                    if m % 8 > 1:
                        continue
                    a = shot(dt.datetime(2027, month, 21, tzinfo=LIMA) + dt.timedelta(minutes=m), place, Weather(cover=.3), (320, 200))
                    if m % 8 == 1:
                        d = np.abs(a - before).mean()
                        worst = max(worst, d)
                        self.assertLess(d, 6, f"{place.name} {month} {m}")
                    before = a
        print(f"\n  largest change in one minute: {worst:.2f} of 255")

    def test_clouds_keep_their_shape_over_the_years(self):
        """Regression: wind used to stretch clouds into lines after a few days."""
        def tilt(t):
            """Vertical against horizontal edges of the cloud shapes alone; lines have almost no side edges."""
            mask = np.abs(shot(t, weather=Weather(cover=.5)) - shot(t))[:170].sum(2) > 24
            return np.diff(mask, axis=0).sum() / max(1, np.diff(mask, axis=1).sum())
        for year, month in ((2026, 12), (2027, 3), (2029, 3), (2035, 7)):
            t = np.median([tilt(dt.datetime(year, month, 20 + i, 12, tzinfo=LIMA)) for i in range(6)])
            self.assertLess(t, 9, f"{year}-{month}")

    def test_sizes(self):
        for size in ((1920, 1080), (3840, 1080), (1080, 1920), (1366, 768)):
            self.assertEqual(render(dt.datetime(2026, 12, 27, 18, tzinfo=LIMA), size=size).shape, (size[1], size[0], 3))
        with self.assertRaises(ValueError):
            render(dt.datetime(2026, 12, 27, 18, tzinfo=LIMA), size=(0, 10))
