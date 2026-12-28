"""Run on a private Xvfb display only, with build/bite on PATH."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bitenative/probes"))
from support import connect, until  # noqa: E402
import guard  # noqa: E402

SWAP = os.environ.get("BITE_SWAP", ROOT / "scripts/executable_bite-swap")


class Swap(unittest.TestCase):
    def setUp(self):
        self.addCleanup(connect().close)
        self.assertFalse(guard.instances())
        home = self.enterContext(tempfile.TemporaryDirectory())
        self.env = dict(os.environ, HOME=home, XDG_RUNTIME_DIR=home)
        self.rc = Path(home) / ".imwheelrc"
        self.rc.write_text('"^.*"\nNone, Up, Button4, 7\nNone, Down, Button5, 7\n')
        self.addCleanup(self.cleanup)

    def start(self):
        self.p = subprocess.Popen(guard.TEST_ARGS, env=self.env,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        until(guard.instances, "fixture")
        self.addCleanup(self.p.poll)

    def cleanup(self):
        if not guard.instances():
            subprocess.run(["bite", "stop"], capture_output=True)
            if hasattr(self, "p"):
                until(guard.instances, "restore")
        for pid, args in guard.instances().items():
            guard.stop(pid, args)
        if hasattr(self, "p"):
            self.p.wait(3)

    def cli(self, *args, code=0):
        p = subprocess.run([SWAP, *args], env=self.env, text=True, capture_output=True, timeout=10)
        self.assertEqual(p.returncode, code, p.stderr)
        return p.stderr if code else p.stdout

    def test_options(self):
        self.assertIn("usage: bite-swap", self.cli("--help"))
        self.assertIn("--bad", self.cli("--bad", code=2))
        self.assertIn("none", self.cli("status"))
        self.start()
        self.assertTrue(self.cli("status", "--plain").isascii())
        self.assertEqual(self.cli("--quiet", "status"), "")
        self.assertEqual(json.loads(self.cli("--dry-run", "--json"))["factor"], 91.875)
        self.rc.unlink()
        self.assertIn(str(self.rc), self.cli("bite", code=2))
        self.rc.write_text("bad")
        self.assertIn(str(self.rc), self.cli("bite", code=2))
        self.assertIn(self.p.pid, guard.instances())

    def test_toggle(self):
        self.start()
        self.assertIn("bite", self.cli())
        self.assertFalse(guard.instances())
        self.assertIn("bite", self.cli("bite"))
        self.assertEqual(json.loads(self.cli("status", "--json"))["factor"], 91.875)
        self.assertIn("imwheel", self.cli())
        self.assertEqual(list(guard.instances().values()), [guard.TEST_ARGS])
        self.assertIn("imwheel", self.cli("imwheel"))
        self.cli("bite")
        result = subprocess.run(["bite", "status"], capture_output=True)
        self.assertEqual(result.stdout, b"running\n")
        subprocess.run(["bite", "stop"], check=True)
        until(guard.instances, "automatic restoration")

    def test_unmanaged(self):
        p = subprocess.Popen(["bite", "run"], stderr=subprocess.PIPE)
        try:
            self.assertIn(b"running", p.stderr.readline())
            self.cli("imwheel", code=3)
            self.assertIsNone(p.poll())
        finally:
            p.terminate()
            p.wait(3)
            p.stderr.close()

    def test_crash(self):
        import signal
        self.start()
        self.cli("bite")
        state = next(p for p in Path(self.env["HOME"]).glob("bite-swap-*/*") if not p.suffix)
        pid = int(state.read_text())
        self.assertIn(os.fsencode(state.with_suffix(".conf")), Path(f"/proc/{pid}/cmdline").read_bytes())
        self.assertEqual(state.with_suffix(".conf").read_text(), "factor=91.875\nmomentum=true\ncopy=false\n")
        os.kill(pid, signal.SIGKILL)
        until(guard.instances, "crash recovery")

    def test_failed_launch_restores(self):
        self.start()
        fake = Path(self.env["HOME"]) / "bite"
        fake.write_text('#!/bin/sh\nif [ "$1" = run ]; then exit 5; fi\nexec "$REAL_BITE" "$@"\n')
        fake.chmod(0o755)
        self.env["REAL_BITE"] = str(ROOT / "build/bite")
        self.env["PATH"] = str(fake.parent) + ":" + self.env["PATH"]
        self.cli("bite", code=3)
        self.assertEqual(list(guard.instances().values()), [guard.TEST_ARGS])
