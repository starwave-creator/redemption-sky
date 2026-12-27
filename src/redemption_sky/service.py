"""The background loop: draw, show, wait. Wakes up right after the computer sleeps."""
from __future__ import annotations

import datetime as dt
import logging
import signal
import threading
import time

from . import APP, astro, desktop, scene, store
from .weather import Station

log = logging.getLogger(APP)
FAST, SLOW, NAP = 60, 300, 15  # seconds


def pace(sun_altitude: float) -> int:
    """Every minute while the light changes or the sun is on screen; every five otherwise."""
    return FAST if -12 < sun_altitude < 20 else SLOW


class Service:
    def __init__(self, wallpaper=None, station=None, clock=time.time, size=desktop.screen_size, stop=None):
        self.wallpaper = wallpaper or desktop.Wallpaper()
        self.station = station or Station()
        self.clock, self.size, self.stop = clock, size, stop or threading.Event()

    def step(self) -> int | None:
        """Draws once. Returns seconds until the next one, or None when it should end."""
        state = store.read(store.state_file())
        if not state.get("enabled"):
            log.info("turned off, leaving")
            return None
        if state.get("shown") and not self.wallpaper.ours():
            log.info("another wallpaper was chosen: turning off and leaving it in place")
            store.write(store.state_file(), {"enabled": False})
            return None
        now = dt.datetime.fromtimestamp(self.clock(), dt.timezone.utc)
        place = store.load_place()
        image = scene.render(now, place, self.station.current(place), self.size())
        self.wallpaper.show(image, now.strftime("%Y%m%d-%H%M%S"))
        # Read again: 'off' may have run while this picture was being drawn.
        state = store.read(store.state_file())
        if state.get("enabled") and not state.get("shown"):
            store.write(store.state_file(), state | {"shown": True})
        return pace(astro.observe(now, place.latitude, place.longitude).sun.altitude)

    def run(self) -> None:
        fails = 0
        while not self.stop.is_set():
            try:
                wait = self.step()
                fails = 0
            except Exception:
                fails += 1
                log.exception("could not draw (%d in a row)", fails)
                if fails >= 10:
                    raise  # systemd starts it again
                wait = FAST
            if wait is None:
                return
            # Short naps on the wall clock: a suspended PC catches up within seconds.
            start = self.clock()
            while 0 <= self.clock() - start < wait:
                if self.stop.wait(min(NAP, max(.05, wait - (self.clock() - start)))):
                    return


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    service = Service()
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: service.stop.set())
    service.run()
