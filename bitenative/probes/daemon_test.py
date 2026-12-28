"""Exercise the built daemon and external X clients only on a private server."""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile
import time
import unittest

from Xlib import X, Xatom
from Xlib.ext import xtest
from support import connect, until
from transfer import LIMIT, Peer, offer, read

BIN = os.environ.get("BITE_BINARY", str(Path(__file__).resolve().parents[2] / "build/bite"))


def run(*args, data=b"", expected=0):
    p = subprocess.run([BIN, *args], input=data, capture_output=True, timeout=5)
    if p.returncode != expected:
        raise AssertionError(f"{args[0]} exited {p.returncode}, expected {expected}")
    return p.stdout


class Daemon(unittest.TestCase):
    def setUp(self):
        self.d = connect()
        self.addCleanup(self.d.close)
        self.tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(self.tmp) / "settings"

    def start(self, settings="", dry=False):
        self.path.write_text(settings)
        args = [BIN, "run", "--plain", "--config", self.path]
        if dry:
            args.append("--dry-run")
        p = subprocess.Popen(args, stderr=subprocess.PIPE)
        self.addCleanup(self.close, p)
        import select
        self.assertTrue(select.select([p.stderr], [], [], 4)[0])
        self.assertIn(b"bite ", p.stderr.readline())
        self.assertIsNone(p.poll())
        return p

    def close(self, p):
        if p.poll() is None:
            p.terminate()
            p.wait(4)
        p.stderr.close()

    def primary(self, payload):
        p = subprocess.Popen(["xclip", "-quiet", "-in", "-selection", "primary"],
                             stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        self.addCleanup(self.cleanup_primary, p)
        p.stdin.write(payload)
        p.stdin.close()
        return p

    def cleanup_primary(self, p):
        if p.poll() is None:
            p.terminate()
        p.wait(3)

    def test_absent_and_restart(self):
        run("put", data=b"unused", expected=3)
        for _ in range(3):
            p = self.start()
            self.assertEqual(run("status"), b"running\n")
            run("run", expected=4)
            p.kill()
            p.wait(3)
        p = self.start()
        run("stop")
        self.assertEqual(p.wait(3), 0)
        run("status", expected=3)

    def test_put_boundaries_and_targets(self):
        self.start()
        sample = "café".encode()
        run("put", data=sample)
        self.assertTrue(read("STRING")[0] == sample.decode().encode("latin1"))
        for target in ["TEXT", "UTF8_STRING", "text/plain", "text/plain;charset=utf-8"]:
            self.assertTrue(read(target)[0] == sample)
        self.assertEqual(len(read("TARGETS")[0]), 7)
        self.assertGreater(read("TIMESTAMP")[0][0], 0)
        for size in (262143, 262144, 262145, LIMIT - 1, LIMIT):
            data = b"t" * size
            run("put", data=data)
            self.assertTrue(read()[0] == data)
        for data in (b"", b"\xff", b"a\0b", b"x" * (LIMIT + 1)):
            run("put", data=data, expected=4)
        with ThreadPoolExecutor(3) as pool:
            requests = [pool.submit(read) for _ in range(3)]
            for job in requests:
                self.assertEqual(len(job.result()[0]), LIMIT)

    def test_primary_pause_and_ownership_loss(self):
        self.start()
        run("put", data=b"start")
        self.primary(b"one")
        until(lambda: read()[0] == b"one", "primary mirror")
        run("pause")
        self.assertEqual(run("status"), b"paused\n")
        self.primary(b"paused")
        time.sleep(0.2)
        self.assertTrue(read()[0] == b"one")
        run("resume")
        previous = self.d.get_selection_owner(Xatom.PRIMARY)
        self.primary(b"old")
        until(lambda: self.d.get_selection_owner(Xatom.PRIMARY) not in (X.NONE, previous), "first owner")
        self.primary(b"latest")
        until(lambda: read()[0] == b"latest", "rapid owner change")
        with offer(b"external"):
            time.sleep(0.15)
            self.assertTrue(read()[0] == b"external")

    def test_large_primary(self):
        self.start()
        run("put", data=b"start")
        data = b"m" * LIMIT
        self.primary(data)
        until(lambda: read()[0] == data, "incoming and outgoing INCR")

    def test_manager_exit(self):
        with offer(b"", manager=True):
            p = self.start()
            run("put", data=b"handoff")
            p.terminate()
            self.assertEqual(p.wait(4), 0)
            self.assertTrue(read()[0] == b"handoff")

    def test_no_manager(self):
        p = self.start()
        run("put", data=b"gone")
        p.terminate()
        self.assertEqual(p.wait(3), 0)
        with self.assertRaises(LookupError):
            read()

    def test_dry_run(self):
        with offer(b"existing"):
            p = self.start("factor=7", dry=True)
            self.primary(b"private-fixture")
            time.sleep(0.25)
            run("status", expected=3)
            self.assertTrue(read()[0] == b"existing")
            p.terminate()
            out = p.communicate(timeout=4)[1]
            self.assertIn(b"PRIMARY", out)
            self.assertNotIn(b"private-fixture", out)

    def test_skip_xtest(self):
        self.start("factor=7")
        w = self.d.screen().root.create_window(0, 0, 500, 300, 0, X.CopyFromParent,
                                               event_mask=X.ButtonPressMask | X.ButtonReleaseMask)
        w.map()
        w.warp_pointer(50, 50)
        for _ in range(10):
            xtest.fake_input(self.d, X.ButtonPress, 5)
            xtest.fake_input(self.d, X.ButtonRelease, 5)
        self.d.sync()
        time.sleep(0.15)
        events = [self.d.next_event() for _ in range(self.d.pending_events())]
        self.assertEqual(sum(e.type == X.ButtonPress for e in events), 10)
        self.assertEqual(sum(e.type == X.ButtonRelease for e in events), 10)

    def test_limits_and_no_copy(self):
        self.start("limit=8\ncopy=false")
        run("put", data=b"accepted")
        run("put", data=b"too large", expected=4)
        self.primary(b"no")
        time.sleep(0.25)
        self.assertTrue(read()[0] == b"accepted")

    def test_conflict(self):
        root = self.d.screen().root
        root.grab_button(4, 0, False, X.ButtonPressMask, X.GrabModeAsync, X.GrabModeAsync, X.NONE, X.NONE)
        self.d.sync()
        self.path.write_text("factor=7")
        run("run", "--config", self.path, expected=5)

    def test_invalid_factor_overflow(self):
        self.path.write_text("factor=4294967297")
        run("run", "--config", self.path, expected=2)

    def test_fast_profile(self):
        p = self.start("factor=17.5\nmomentum=true\ncopy=false")
        self.assertEqual(run("status"), b"running\n")
        run("pause")
        self.assertEqual(run("status"), b"paused\n")
        self.assertIsNone(p.poll())

    def test_bar_keeps_original_wheel_only(self):
        root = self.d.screen().root
        frame = root.create_window(0, 0, 400, 100, 0, X.CopyFromParent)
        frame.set_wm_class("i3-frame", "i3-frame")
        frame.map()
        bench = Path(__file__).resolve().parents[2] / "build/bite-measure"
        for parent in (root, frame):
            with self.subTest(parent=parent.id):
                bar = parent.create_window(0, 0, 400, 100, 0, X.CopyFromParent,
                                           event_mask=X.ButtonPressMask)
                bar.set_wm_class("BloodBar", "BloodBar")
                bar.map()
                bar.warp_pointer(40, 40)
                xtest.fake_input(self.d, X.ButtonPress, 5)
                xtest.fake_input(self.d, X.ButtonRelease, 5)
                self.d.sync()
                subprocess.run([bench, "glide"], input=b"go", capture_output=True, check=True, timeout=4)
                self.d.sync()
                events = [self.d.next_event() for _ in range(self.d.pending_events())]
                bar.destroy()
                self.assertEqual(sum(e.type == X.ButtonPress for e in events), 1)

    def test_boost_delivery(self):
        self.check_delivery("boost", 3, 90)

    def test_smooth_profile_delivery(self):
        self.check_delivery("smooth", 2, 60)

    def test_double_profile_delivery(self):
        self.check_delivery("double", 5, 34)

    def test_quarter_delivery(self):
        self.check_delivery("quarter", 4, 4)

    def test_paced_delivery(self):
        self.check_delivery("paced", 5, 16)

    def test_glide_delivery(self):
        self.check_delivery("glide", 33, 36)

    def check_delivery(self, mode, initial, total):
        w = self.d.screen().root.create_window(0, 0, 400, 200, 0, X.CopyFromParent,
                                               event_mask=X.ButtonPressMask | X.ButtonReleaseMask)
        w.map()
        bench = Path(__file__).resolve().parents[2] / "build/bite-measure"
        self.d.screen().root.change_attributes(event_mask=X.ButtonPressMask | X.ButtonReleaseMask)
        for leave in (False, True):
            w.warp_pointer(40, 40)
            self.d.sync()
            with subprocess.Popen([bench, mode], stdout=subprocess.PIPE, stdin=subprocess.PIPE) as p:
                self.assertEqual(p.stdout.readline(), b"ready\n")
                if leave:
                    self.d.screen().root.warp_pointer(600, 500)
                    self.d.sync()
                p.communicate(b"go\n", timeout=4)
                self.assertEqual(p.returncode, 0)
            self.d.sync()
            events = [self.d.next_event() for _ in range(self.d.pending_events())]
            expected = initial if leave else total
            for kind in (X.ButtonPress, X.ButtonRelease):
                self.assertEqual(sum(e.type == kind for e in events), expected)

    def test_emission_latency(self):
        w = self.d.screen().root.create_window(0, 0, 400, 200, 0, X.CopyFromParent,
                                               event_mask=X.ButtonPressMask | X.ButtonReleaseMask)
        w.map()
        w.warp_pointer(40, 40)
        self.d.sync()
        bench = Path(__file__).resolve().parents[2] / "build/bite-measure"
        result = subprocess.run([bench], capture_output=True, timeout=8, check=True)
        times = sorted(map(int, result.stdout.splitlines()))
        self.assertEqual(len(times), 200)
        self.d.sync()
        events = [self.d.next_event() for _ in range(self.d.pending_events())]
        self.assertEqual(sum(e.type == X.ButtonPress for e in events), 1200)
        self.assertEqual(sum(e.type == X.ButtonRelease for e in events), 1200)
        print(f"Decision through XFlush p95 {times[189]} ns on Xvfb")
        self.assertLess(times[189], 1000000)

    def test_resources(self):
        p = self.start()
        proc = Path(f"/proc/{p.pid}")
        time.sleep(0.2)

        def cpu():
            return int((proc / "schedstat").read_text().split()[0]) / 1e9

        def memory(field):
            for line in (proc / "status").read_text().splitlines():
                if line.startswith(field):
                    return int(line.split()[1])
            self.fail("missing memory counter")

        start = time.monotonic()
        consumed = cpu()
        time.sleep(3)
        percent = 100 * (cpu() - consumed) / (time.monotonic() - start)
        rss = memory("VmRSS:")
        run("put", data=b"x" * LIMIT)
        self.assertEqual(len(read()[0]), LIMIT)
        print(f"Idle CPU {percent:.3f}% over 3s, RSS {rss} KiB, 4 MiB transfer peak {memory('VmHWM:')} KiB")
        self.assertLess(percent, 0.1)
        self.assertLess(rss, 10240)

    def test_interrupted_requests(self):
        self.start()
        data = b"a" * 262144
        run("put", data=data)
        for _ in range(4):
            peer = Peer()
            self.addCleanup(peer.close)
            peer.convert("UTF8_STRING")
            self.assertTrue(peer.window.get_attributes().all_event_masks & X.StructureNotifyMask)
        with self.assertRaises(LookupError):
            read()
        time.sleep(2.2)
        self.assertTrue(read()[0] == data)
        self.assertFalse(peer.window.get_attributes().all_event_masks & X.StructureNotifyMask)

    def test_drag_release(self):
        self.start()
        run("put", data=b"before")
        xtest.fake_input(self.d, X.ButtonPress, 1)
        self.d.sync()
        try:
            self.primary(b"release")
            time.sleep(0.25)
            self.assertTrue(read()[0] == b"before")
        finally:
            xtest.fake_input(self.d, X.ButtonRelease, 1)
            self.d.sync()
        until(lambda: read()[0] == b"release", "drag release")

    def test_tmux_hook(self):
        self.start("copy=false")
        run("put", data=b"before")
        tmux = ["tmux", "-S", self.tmp + "/socket", "-f", "/dev/null"]
        env = dict(os.environ, PATH=str(Path(BIN).parent) + ":" + os.environ["PATH"])

        def command(*args):
            return subprocess.check_output([*tmux, *args], text=True, env=env, timeout=3).strip()

        command("new-session", "-d", "printf fixture; sleep 30")
        self.addCleanup(command, "kill-server")
        hook = Path(__file__).resolve().parents[2] / "examples/bite.tmux.conf"
        command("source-file", str(hook))
        until(lambda: "fixture" in command("capture-pane", "-p"), "tmux fixture")
        for table in ("copy-mode", "copy-mode-vi"):
            binding = command("list-keys", "-T", table, "MouseDragEnd1Pane")
            self.assertIn("copy-pipe-no-clear", binding)
            self.assertIn("bite put", binding)
        command("copy-mode")
        for op in ("start-of-line", "begin-selection", "end-of-line"):
            command("send-keys", "-X", op)
        command("send-keys", "-X", "copy-pipe-no-clear", "bite put")
        until(lambda: read()[0].strip() == b"fixture", "tmux clipboard")
        self.assertEqual(command("display", "-p", "#{selection_present}"), "1")
