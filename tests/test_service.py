import os
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from redemption_sky import __main__ as cli
from redemption_sky import desktop, store
from redemption_sky.scene import Place, Weather
from redemption_sky.service import Service, pace

OLD = "file:///home/me/.local/share/backgrounds/redemption-dusk.jpg"


class Fake:
    """GNOME settings in a dictionary."""
    def __init__(self):
        self.v = {k: OLD if "uri" in k[1] else "zoom" for k in desktop.KEYS}
        self.v[desktop.LOCK, "picture-options"] = "scaled"
    def get(self, s, k): return self.v[s, k]
    def set(self, s, k, v): self.v[s, k] = v
    def flush(self): pass


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        env = {f"XDG_{n}_HOME": f"{self.tmp.name}/{n} dir" for n in ("CONFIG", "STATE", "DATA")}
        p = mock.patch.dict(os.environ, env)
        p.start()
        self.addCleanup(p.stop)
        self.gnome = Fake()
        self.before = dict(self.gnome.v)
        self.wall = desktop.Wallpaper(self.gnome)
        self.now, self.asked = 1_798_413_300.0, []
        station = mock.Mock()
        station.current.return_value = Weather()
        self.service = Service(self.wall, station, lambda: self.now, lambda: (320, 200))
        self.control = lambda *a: self.asked.append(a) or subprocess.CompletedProcess(a, 0, "", "")

    def on(self): return cli.turn_on(self.wall, self.control)
    def off(self): return cli.turn_off(self.wall, self.control)
    def pictures(self): return sorted(store.picture_dir().glob("*"))


class Life(Base):
    def test_on_draw_off(self):
        self.assertEqual(self.on(), 0)
        for _ in range(6):
            self.assertIn(self.service.step(), (60, 300))
            self.now += 60
        self.assertTrue(self.wall.ours())
        self.assertEqual(len(self.pictures()), 2)
        shown = self.gnome.get(desktop.BACKGROUND, "picture-uri")
        self.assertIn(shown, [p.as_uri() for p in self.pictures()])
        self.off()
        self.assertEqual(self.gnome.v, self.before)
        self.assertIsNone(self.service.step())

    def test_on_twice_keeps_the_first_wallpaper(self):
        self.on(); self.service.step(); self.on(); self.service.step(); self.off()
        self.assertEqual(self.gnome.v, self.before)

    def test_respects_a_wallpaper_you_choose(self):
        self.on(); self.service.step()
        self.gnome.set(desktop.BACKGROUND, "picture-uri", "file:///mine.png")
        self.assertIsNone(self.service.step())
        self.assertEqual(self.gnome.get(desktop.BACKGROUND, "picture-uri"), "file:///mine.png")
        self.off()
        self.assertEqual(self.gnome.get(desktop.BACKGROUND, "picture-uri"), "file:///mine.png")

    def test_chosen_wallpaper_then_on_again(self):
        self.on(); self.service.step()
        for k in ("picture-uri", "picture-uri-dark"):
            self.gnome.set(desktop.BACKGROUND, k, "file:///mine.png")
        self.service.step(); self.on(); self.service.step(); self.off()
        self.assertEqual(self.gnome.get(desktop.BACKGROUND, "picture-uri"), "file:///mine.png")

    def test_failed_start_changes_nothing(self):
        bad = lambda *a: subprocess.CompletedProcess(a, int(a[0] in ("enable", "restart")), "", "boom")
        self.assertEqual(cli.turn_on(self.wall, bad), 1)
        self.assertEqual(self.gnome.v, self.before)
        self.assertFalse(store.read(store.state_file()).get("enabled"))

    def test_off_when_never_on(self):
        self.off()
        self.assertEqual(self.gnome.v, self.before)

    def test_broken_files_are_harmless(self):
        for text in ("", "{", "[]", '{"name": 1, "latitude": "x"}', '{"name":"a","latitude":999,"longitude":0}'):
            store.config_file().parent.mkdir(parents=True, exist_ok=True)
            store.config_file().write_text(text)
            self.assertEqual(store.load_place(), Place())
        store.state_file().parent.mkdir(parents=True, exist_ok=True)
        store.state_file().write_text("{broken")
        self.assertIsNone(self.service.step())

    def test_wakes_up_after_sleep(self):
        """The wall clock jumps eight hours; the next image comes at the next nap, not minutes later."""
        self.on()
        naps = []
        class Stop(threading.Event):
            def wait(s, t):
                naps.append(t)
                self.now += 8 * 3600
                return len(naps) > 1
        self.service.stop = Stop()
        with mock.patch.object(self.service, "step", side_effect=[300, 300]) as step:
            self.service.run()
        self.assertEqual(step.call_count, 2)
        self.assertLessEqual(max(naps), 15)

    def test_a_failed_drawing_does_not_kill_it(self):
        self.service.stop = mock.Mock(is_set=lambda: False)
        self.service.stop.wait.side_effect = lambda t: setattr(self, "now", self.now + 61)
        with mock.patch.object(self.service, "step", side_effect=[OSError("disk full"), 60, None]) as step, self.assertLogs("redemption-sky"):
            self.service.run()
        self.assertEqual(step.call_count, 3)

    def test_pace(self):
        self.assertEqual([pace(a) for a in (-40, -5, 0, 15, 50)], [300, 60, 60, 60, 300])


class Commands(Base):
    def test_preview_and_location(self):
        out = Path(self.tmp.name) / "a.png"
        with mock.patch.object(cli, "systemctl", self.control), mock.patch("builtins.print"):
            self.assertEqual(cli.main(["preview", "--at", "2026-12-27 18:15", "--size", "320x200", "-o", str(out)]), 0)
            self.assertTrue(out.exists())
            self.assertEqual(cli.main(["preview", "--at", "yesterday"]), 2)
            self.assertEqual(cli.main(["preview", "--size", "big"]), 2)
            self.assertEqual(cli.main(["location", "-13.53", "-71.97", "--name", "Cusco"]), 0)
            self.assertEqual(store.load_place(), Place("Cusco", -13.53, -71.97))
            self.assertEqual(cli.main(["location", "200", "0"]), 2)
