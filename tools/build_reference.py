"""Writes tests/fixtures/ephem.json with PyEphem positions, the independent reference for astro.py."""
import datetime as dt
import json
import math

import ephem

rows = []
for lat, lon in ((-12.05, -77.04), (40.4, -3.7), (64.1, -21.9), (-54.8, -68.3), (0.0, 179.9)):
    for i in range(120):
        t = dt.datetime(2026, 12, 27) + dt.timedelta(hours=i * 73.37)
        o = ephem.Observer()
        o.lat, o.lon, o.pressure, o.date = str(lat), str(lon), 0, t
        s, m = ephem.Sun(o), ephem.Moon(o)
        waxing = math.sin(float(ephem.Ecliptic(m).lon) - float(ephem.Ecliptic(s).lon)) > 0
        rows.append([t.isoformat(), lat, lon, *(round(math.degrees(v), 4) for v in (s.alt, s.az, m.alt, m.az)), round(m.phase / 100, 4), waxing])
json.dump(rows, open("tests/fixtures/ephem.json", "w"))
