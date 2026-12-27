"""Turns d3-celestial's stars.6.json into the compact table used at run time.

Usage: python3 tools/build_stars.py stars.6.json src/redemption_sky/data/stars.f32
Columns: right ascension (deg), declination (deg), magnitude, B-V colour. J2000.
"""
import json
import sys

import numpy as np

rows = []
for f in json.load(open(sys.argv[1]))["features"]:
    ra, dec = f["geometry"]["coordinates"]
    p = f["properties"]
    if p["mag"] < 6:
        rows.append((ra % 360, dec, p["mag"], float(p["bv"] or 0)))
np.array(rows, "<f4").tofile(sys.argv[2])
print(len(rows), "stars")
