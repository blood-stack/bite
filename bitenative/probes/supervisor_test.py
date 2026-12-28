"""Kill the caller mid-test. Its separate guard must restore the fixture."""
import os
from pathlib import Path
import select
import subprocess
import sys
import time
import unittest

from support import connect, until
from guard import instances, suspend, TEST_ARGS, stop


class Supervisor(unittest.TestCase):
    def setUp(self):
        self.d = connect()
        self.addCleanup(self.d.close)
        self.assertFalse(instances())
        self.original = subprocess.Popen(TEST_ARGS, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL)
        self.addCleanup(self.cleanup)
        until(lambda: self.original.pid in instances(), "test imwheel start")
        time.sleep(0.2)

    def cleanup(self):
        for pid in instances():
            stop(pid, TEST_ARGS)
        self.original.wait(3)

    def restored(self):
        pids = until(instances, "independent restarter")
        self.assertEqual(len(pids), 1)
        self.assertNotIn(self.original.pid, pids)
        self.assertEqual(list(pids.values())[0], TEST_ARGS)

    def test_normal(self):
        with suspend(TEST_ARGS, 5):
            self.assertFalse(instances())
        self.restored()

    def test_forced_death(self):
        program = ("from guard import suspend, TEST_ARGS; import time\n"
                   "with suspend(TEST_ARGS, 12) as pid:\n"
                   " print(pid, flush=True)\n time.sleep(15)")
        with subprocess.Popen([sys.executable, "-c", program], cwd=Path(__file__).parent,
                              stdout=subprocess.PIPE, text=True) as caller:
            try:
                self.assertTrue(select.select([caller.stdout], [], [], 5)[0])
                guard_fd = os.pidfd_open(int(caller.stdout.readline()))
                self.addCleanup(os.close, guard_fd)
                self.assertFalse(instances())
            finally:
                caller.kill()
                caller.wait()
        self.assertTrue(select.select([guard_fd], [], [], 5)[0])
        self.restored()

    def test_deadline(self):
        with suspend(TEST_ARGS, 1):
            self.assertFalse(instances())
            self.restored()

    def test_wrong_argv_refused(self):
        with self.assertRaises(RuntimeError):
            with suspend(["/usr/bin/imwheel"], 3):
                self.fail("wrong process paused")
        self.assertEqual(list(instances()), [self.original.pid])
