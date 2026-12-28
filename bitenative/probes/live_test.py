"""Run the live measurement path in isolation before the physical test."""
import os
import subprocess
import unittest

from guard import TEST_ARGS, instances, stop
from support import connect, until
from live import measure, matches_baseline


class Live(unittest.TestCase):
    def test_physical_baseline(self):
        self.assertTrue(matches_baseline([3], 360))
        self.assertFalse(matches_baseline([3], 360, final=True))
        self.assertTrue(matches_baseline([3, 3], 720, final=True))
        self.assertFalse(matches_baseline([3], 720))
        self.assertFalse(matches_baseline([], 0))
        self.assertFalse(matches_baseline([1, 5], 720))
        self.assertFalse(matches_baseline([3, 3], 120))
        self.assertTrue(matches_baseline([3, 3], 720))

    def test_smooth_delivery(self):
        from live import smooth_delivery
        # Four emulated buttons cannot represent 4.25 increments.
        self.assertTrue(smooth_delivery([4], 510, [510], [120], 3, 3, 0, (0, 0)))
        self.assertFalse(matches_baseline([4], 510))
        self.assertFalse(smooth_delivery([3], 390, [450], [120], 3, 3, 0, (60, 0)))
        self.assertFalse(smooth_delivery([4], 510, [510], [120], 3, 2, 0, None))
        self.assertFalse(smooth_delivery([4], 510, [510], [120], 3, 3, 0, (30, -30)))
        self.assertFalse(smooth_delivery([4], 510, [510], [120], 3, 3, 1, (0, 0)))
        self.assertFalse(smooth_delivery([1], 510, [510], [120], 3, 3, 0, (0, 0)))
        self.assertFalse(smooth_delivery([4], 480, [510], [120], 3, 3, 0, (0, 0)))

    def test_directional_gap(self):
        self.assertFalse(matches_baseline([3], 390))
        from live import split_gap
        self.assertEqual(split_gap(450, 390, 3, 3, 150, 90), (60, 0))
        self.assertEqual(split_gap(450, 390, 3, 3, 150, 130), (20, 40))
        self.assertIsNone(split_gap(450, 390, 3, 2, 150, 130))
        self.assertIsNone(split_gap(450, 390, 1, 1, 450, 390))

    def test_scroll_evidence(self):
        from live import parse_motion
        self.assertEqual(parse_motion("6,750,120"), ([6], [750.0], [120.0]))
        self.assertEqual(parse_motion("0,30,120 3,360,120"), ([0, 3], [30.0, 360.0], [120.0, 120.0]))
        self.assertEqual(parse_motion(""), ([], [], []))

    def test_one_supervised_window(self):
        d = connect()
        self.addCleanup(d.close)
        self.assertFalse(instances())
        with subprocess.Popen(TEST_ARGS, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as before:
            try:
                until(instances, "fixture start")
                result = measure(os.environ["BITE_PROBE"], TEST_ARGS, seconds=1)
                self.assertEqual(result, ([], 0, False))
                self.assertEqual(list(instances().values()), [TEST_ARGS])
                self.assertNotIn(before.pid, instances())
            finally:
                for pid in instances():
                    stop(pid, TEST_ARGS)
