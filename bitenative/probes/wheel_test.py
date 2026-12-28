"""Measure actual X deliveries in a disposable server."""
import os
import select
import subprocess
import time
import unittest
from contextlib import contextmanager
from support import connect

from Xlib import X, XK
from Xlib.ext import xtest


@contextmanager
def filter_process(mode, window):
    with subprocess.Popen([os.environ["BITE_PROBE"], mode, str(window.id)],
                          stdout=subprocess.PIPE, text=True) as proc:
        try:
            assert select.select([proc.stdout], [], [], 3)[0], "grab timed out"
            assert proc.stdout.readline().strip() == "ready", "grab failed"
            yield proc
        finally:
            proc.terminate()
            proc.wait(timeout=3)


class Wheel(unittest.TestCase):
    def setUp(self):
        self.d = connect()
        self.addCleanup(self.d.close)
        self.root = self.d.screen().root
        self.w = self.root.create_window(
            20, 20, 500, 300, 0, X.CopyFromParent,
            event_mask=X.ButtonPressMask | X.ButtonReleaseMask)
        self.w.map()
        self.w.warp_pointer(50, 50)
        self.d.sync()

    def clicks(self, button, repeats=1):
        for _ in range(repeats):
            xtest.fake_input(self.d, X.ButtonPress, button)
            xtest.fake_input(self.d, X.ButtonRelease, button)
        self.d.sync()

    def key(self, name, pressed):
        code = self.d.keysym_to_keycode(XK.string_to_keysym(name))
        self.assertTrue(code)
        xtest.fake_input(self.d, X.KeyPress if pressed else X.KeyRelease, code)
        self.d.sync()

    def delivered(self, button, count):
        presses, releases = 0, 0
        deadline = time.monotonic() + 1.5
        while time.monotonic() < deadline:
            while self.d.pending_events():
                event = self.d.next_event()
                if event.type in (X.ButtonPress, X.ButtonRelease) and event.detail == button:
                    presses += event.type == X.ButtonPress
                    releases += event.type == X.ButtonRelease
            if not select.select([self.d], [], [], 0.06)[0] and releases >= count:
                break
        self.assertEqual((presses, releases), (count, count), f"button {button}")

    def test_control(self):
        self.clicks(4)
        self.delivered(4, 1)

    def exercise(self, mode):
        for _ in range(2):
            with filter_process(mode, self.root) as proc:
                self.clicks(4)
                self.delivered(4, 7)
                self.clicks(5, 30)
                self.delivered(5, 210)
                for key in ("Caps_Lock", "Num_Lock", "Caps_Lock", "Num_Lock"):
                    self.key(key, True)
                    self.key(key, False)
                    self.clicks(5)
                    self.delivered(5, 7)
                for key in ("Control_L", "Shift_L", "Alt_L"):
                    self.key(key, True)
                    self.clicks(4)
                    self.key(key, False)
                    self.delivered(4, 1)
                for button in (6, 7, 8, 9):
                    self.clicks(button)
                    self.delivered(button, 1)
                xtest.fake_input(self.d, X.ButtonPress, 1)
                self.clicks(5)
                xtest.fake_input(self.d, X.ButtonRelease, 1)
                self.d.sync()
                self.delivered(5, 1)
                proc.kill()
                proc.wait(timeout=3)
            self.clicks(4)
            self.delivered(4, 1)

    def test_passive(self):
        self.exercise("core")

    def test_xi2(self):
        self.exercise("xi")
