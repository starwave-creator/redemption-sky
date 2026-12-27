import io
import json
import unittest
import urllib.error

from redemption_sky.scene import Place, Weather
from redemption_sky.weather import EVERY, Station, WeatherError, fetch, interpret

GOOD = {"cloud_cover": 50, "cloud_cover_low": 40, "cloud_cover_mid": 10, "cloud_cover_high": 0, "weather_code": 2}


def says(body):
    def opener(request, timeout):
        if isinstance(body, Exception):
            raise body
        return io.BytesIO(body)
    return opener


class Reading(unittest.TestCase):
    def test_meaning(self):
        clear = interpret(GOOD | dict(cloud_cover_low=0, cloud_cover_mid=0, weather_code=0))
        self.assertEqual(clear, Weather())
        self.assertEqual(interpret(GOOD | dict(cloud_cover_low=100, weather_code=3)).overcast, 1)
        veil = interpret(GOOD | dict(cloud_cover_low=0, cloud_cover_mid=0, cloud_cover_high=100))
        self.assertEqual(veil.overcast, 0)
        self.assertGreaterEqual(interpret(GOOD | dict(weather_code=51)).mist, .7)

    def test_every_failure_is_one_error(self):
        bad = [urllib.error.URLError("no network"), TimeoutError(), ConnectionResetError(), b"", b"<html>", b"[]", b"null", b"{}", b'{"current": null}', b"\xff\xfe"]
        bad += [json.dumps({"current": GOOD | {"cloud_cover_low": v}}).encode() for v in (None, "x", -1, 101, True)]
        bad += [b'{"current": {"cloud_cover_low": NaN}}', json.dumps({"current": GOOD | {"weather_code": None}}).encode()]
        for b in bad:
            with self.assertRaises(WeatherError, msg=repr(b)):
                fetch(Place(), opener=says(b))

    def test_only_sends_rounded_place(self):
        seen = []
        def opener(request, timeout):
            seen.append(request.full_url)
            return io.BytesIO(json.dumps({"current": GOOD}).encode())
        fetch(Place("x", -12.0512345, -77.0498765), opener=opener)
        self.assertIn("latitude=-12.05&longitude=-77.05&", seen[0])


class Over_time(unittest.TestCase):
    def setUp(self):
        self.now, self.calls, self.reply = 1e9, 0, Weather(overcast=1)
        def fetcher(place):
            self.calls += 1
            if isinstance(self.reply, Exception):
                raise self.reply
            return self.reply
        self.s = Station(fetcher, lambda: self.now)

    def go(self, minutes):
        self.now += minutes * 60
        return self.s.current(Place())

    def test_asks_every_half_hour(self):
        for _ in range(24 * 60):
            self.go(1)
        self.assertLessEqual(self.calls, 24 * 3600 / EVERY + 1)

    def test_changes_slowly(self):
        self.go(0)
        self.reply, last = Weather(), 1
        for _ in range(120):
            v = self.go(1).overcast
            self.assertLess(last - v, .1)
            last = v
        self.assertLess(last, .01)

    def test_offline_keeps_then_clears_then_recovers(self):
        self.go(0)
        self.reply = WeatherError("down")
        for _ in range(100):
            self.go(1)
        self.assertGreater(self.go(1).overcast, .99)
        for _ in range(150):
            self.go(1)
        self.assertLess(self.go(1).overcast, .05)
        self.reply = Weather(overcast=1)
        for _ in range(120):
            self.go(1)
        self.assertGreater(self.go(1).overcast, .9)

    def test_after_sleep_shows_the_new_weather_at_once(self):
        self.go(0)
        self.reply = Weather(mist=.5)
        self.assertEqual(self.go(600), Weather(mist=.5))

    def test_clock_moved_back(self):
        self.go(0)
        self.reply = Weather()
        self.go(-60 * 24 * 30)
        self.assertEqual(self.calls, 2)
