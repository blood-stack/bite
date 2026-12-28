"""Real Chrome and terminal clients under Xvfb, using only disposable text."""
import os
import re
import select
import subprocess
import tempfile
import time
import unittest
from contextlib import contextmanager
from pathlib import Path

from Xlib import X, XK, protocol
from Xlib.ext import xtest

from support import application, chrome_command, connect, title, until, window
from wheel_test import filter_process

HERE = Path(__file__).resolve().parent
MARKER = "BiteFixture"
SAMPLE = "alpha café beta gamma"


class Apps(unittest.TestCase):
    def setUp(self):
        self.d = connect()
        self.addCleanup(self.d.close)
        self.root = self.d.screen().root
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)

    def button(self, n, down):
        xtest.fake_input(self.d, X.ButtonPress if down else X.ButtonRelease, n)
        self.d.sync()

    def click(self, n):
        self.button(n, True)
        self.button(n, False)

    def launch(self, command):
        proc = self.enterContext(application(command))
        w = window(self.d, MARKER)
        if command[0] == "/usr/bin/google-chrome":
            self.addCleanup(self.close_browser, w, proc)
        w.set_input_focus(X.RevertToParent, X.CurrentTime)
        geom = w.get_geometry()
        w.warp_pointer(geom.width // 2, geom.height // 2)
        self.d.sync()
        time.sleep(0.35)
        return w

    def close_browser(self, w, proc):
        w.send_event(protocol.event.ClientMessage(
            window=w, client_type=self.d.intern_atom("WM_PROTOCOLS"),
            data=(32, [self.d.intern_atom("WM_DELETE_WINDOW"), X.CurrentTime, 0, 0, 0])))
        self.d.flush()
        proc.wait(timeout=5)

    def test_scroll_bursts(self):
        w = self.launch(chrome_command(self.path))
        self.click(5)
        until(lambda: "BiteFixture 1 " in title(self.d, w), "first wheel delivery")
        time.sleep(0.45)
        self.click(5)
        until(lambda: "BiteFixture 2 " in title(self.d, w), "second wheel delivery")
        self.assertIn(" bursts=2 first=120 ", title(self.d, w))
        self.assertIn("BiteFixture 2 240 ", title(self.d, w))

    def test_chrome_wheel(self):
        w = self.launch(chrome_command(self.path))

        def metrics():
            match = re.search(r"BiteFixture (\d+) (\d+) (\d+)", title(self.d, w))
            self.assertIsNotNone(match)
            return tuple(map(int, match.groups()))
        self.click(5)
        until(lambda: metrics()[0], "Chrome baseline")
        _, delta, scale = metrics()
        self.assertGreater(delta, 0)
        self.click(4)
        until(lambda: metrics()[0] >= 2, "Chrome upward tick")
        self.assertEqual(metrics()[1], delta, "upward motion polluted downward distance")
        for mode in ["core", "xi"]:
            with filter_process(mode, self.root):
                before = metrics()
                self.click(5)
                until(lambda: metrics()[1] >= before[1] + 7 * delta, f"{mode} delivery")
                time.sleep(0.2)
                events, total, _ = metrics()
                print(f"Chrome {mode} events={events-before[0]} delta={total-before[1]} baseline={delta}")
                self.assertEqual(total - before[1], 7 * delta)
                ctrl = self.d.keysym_to_keycode(XK.string_to_keysym("Control_L"))
                xtest.fake_input(self.d, X.KeyPress, ctrl)
                self.click(4)
                xtest.fake_input(self.d, X.KeyRelease, ctrl)
                self.d.sync()
                until(lambda: metrics()[2] > scale, "Chrome Ctrl+wheel zoom")
                xtest.fake_input(self.d, X.KeyPress, ctrl)
                self.click(5)
                xtest.fake_input(self.d, X.KeyRelease, ctrl)
                self.d.sync()
                until(lambda: metrics()[2] == scale, "Chrome restore zoom")

    @contextmanager
    def observe(self):
        with subprocess.Popen([os.environ["BITE_PROBE"], "observe"],
                              stdout=subprocess.PIPE) as proc:
            try:
                self.assertTrue(select.select([proc.stdout], [], [], 2)[0])
                self.assertEqual(proc.stdout.readline(), b"ready\n")
                yield proc
            finally:
                proc.terminate()
                proc.wait(timeout=2)

    def gesture(self, w, x, y, width, clicks):
        w.warp_pointer(x, y)
        self.d.sync()
        time.sleep(1.15)
        with self.observe() as proc:
            if clicks:
                for _ in range(clicks):
                    self.click(1)
                    time.sleep(0.08)
            else:
                self.button(1, True)
                for step in range(1, 11):
                    w.warp_pointer(x + int(width * step / 10), y)
                    self.d.sync()
                    time.sleep(0.018)
                self.button(1, False)
            time.sleep(0.2)
            events = os.read(proc.stdout.fileno(), 4096) if select.select([proc.stdout], [], [], 1)[0] else b""
        self.assertEqual(events.count(b"R"), clicks or 1)
        return events.count(b"P")

    def read(self, selection):
        result = subprocess.run(["xclip", "-selection", selection, "-o", "-target", "UTF8_STRING"],
                                timeout=3, capture_output=True)
        return result.stdout.decode() if result.returncode == 0 else ""

    def gestures(self, w, left, y, cell, app):
        for clicks in [0, 2, 3]:
            events = self.gesture(w, int(left + cell * 7.5), y, cell * 8, clicks)
            text = self.read("primary")
            print(f"{app} clicks={clicks or 'drag'} PRIMARY notices={events} UTF-8={'é' in text}")
            self.assertTrue("é" in text, "expected UTF-8 fixture")
            if clicks == 2:
                self.assertTrue(text.strip() == "café", "expected word")
            if clicks == 3:
                self.assertTrue(SAMPLE in text, "expected full line")
            self.assertGreater(events, 0)

    def test_chrome_selection(self):
        w = self.launch(chrome_command(self.path))
        top = int(re.search(r"BiteFixture \d+ \d+ \d+ (\d+)", title(self.d, w))[1])
        self.gestures(w, 60, top + 213, 14.45, "Chrome")

    def terminal(self, app, tmux=False, alternate=False, explicit_clipboard=False):
        child = ["/usr/bin/python3", str(HERE / "terminal.py"), str(self.path)]
        if alternate:
            child.append("alternate")
        if tmux:
            config = self.path / "tmux.conf"
            config.write_text("set -g mouse on\nset -s set-clipboard external\nset -g status off\n"
                              "set -g mode-keys vi\nset -g allow-rename off\n")
            self.tmux = ["tmux", "-S", str(self.path / "socket"), "-f", str(config)]
            child = [*self.tmux, "new-session", *child]
        if app == "kitty":
            command = ["kitty", "--config", "NONE", "--title", MARKER,
                       "-o", "linux_display_server=x11", "-o", "copy_on_select=primary",
                       "-o", "clipboard_control=write-clipboard write-primary", *child]
        else:
            command = ["xterm", "-title", MARKER, "-u8", "-fa", "DejaVu Sans Mono",
                       "-fs", "14", "-xrm", "XTerm*allowWindowOps:true",
                       "-xrm", f"XTerm*selectToClipboard:{explicit_clipboard}", "-e", *child]
        w = self.launch(command)
        info = self.path / "size"
        until(info.exists, "terminal geometry")
        rows, cols = map(int, info.read_text().split())
        size = w.get_geometry()
        cell = size.width / cols
        return w, int(3.5 * size.height / rows), cell

    def check_terminal(self, app):
        w, y, cell = self.terminal(app)
        self.gestures(w, 2, y, cell, app)
        (self.path / "osc").touch()
        until(lambda: self.read("clipboard") == SAMPLE, f"{app} OSC 52")

    def test_kitty(self):
        self.check_terminal("kitty")

    def test_xterm(self):
        self.check_terminal("xterm")

    def check_tmux(self, app):
        w, y, cell = self.terminal(app, tmux=True)

        def tmux(*args):
            return subprocess.check_output([*self.tmux, *args], timeout=3, text=True).strip()
        for table in ("copy-mode-vi", "copy-mode"):
            tmux("set", "-g", "mode-keys", "vi" if table.endswith("vi") else "emacs")
            destination = self.path / table
            binding = self.path / "binding.conf"
            body = (HERE / "release.conf").read_text()
            binding.write_text(body.replace("TABLE", table).replace("OUTPUT", str(destination)))
            tmux("source-file", str(binding))
            self.assertIn("copy-pipe-no-clear", tmux("list-keys", "-T", table, "MouseDragEnd1Pane"))
            notices = self.gesture(w, int(cell * 2), y, cell * 14, 0)
            until(destination.exists, "tmux copy-pipe")
            self.assertTrue("café" in destination.read_text(), "expected selected word")
            self.assertEqual(tmux("display", "-p", "#{selection_present}"), "1")
            print(f"{app} {table} drag PRIMARY notices={notices} selection retained")
            tmux("send", "-X", "cancel")
        for clicks in (2, 3):
            notices = self.gesture(w, int(cell * 7.5), y, 0, clicks)
            time.sleep(0.4)
            result = tmux("show-buffer")
            expected = "café" if clicks == 2 else SAMPLE
            self.assertTrue(result == expected, f"tmux {clicks}-click buffer")
            print(f"{app} tmux clicks={clicks} PRIMARY notices={notices}")
        tmux("set-buffer", "-w", SAMPLE)
        selection = "primary" if app == "xterm" else "clipboard"
        until(lambda: self.read(selection) == SAMPLE, f"tmux on {app} OSC 52")

    def test_xterm_explicit_clipboard(self):
        self.terminal("xterm", tmux=True, explicit_clipboard=True)
        subprocess.run([*self.tmux, "set-buffer", "-w", SAMPLE], check=True)
        until(lambda: self.read("clipboard") == SAMPLE, "explicit xterm CLIPBOARD")

    def test_kitty_tmux(self):
        self.check_tmux("kitty")

    def test_xterm_tmux(self):
        self.check_tmux("xterm")

    def test_alternate_screen(self):
        self.terminal("xterm", alternate=True)
        output = self.path / "buttons"
        for mode in ("core", "xi"):
            with filter_process(mode, self.root):
                before = output.stat().st_size
                self.click(5)
                time.sleep(0.3)
                self.assertEqual(output.stat().st_size - before, 7)
