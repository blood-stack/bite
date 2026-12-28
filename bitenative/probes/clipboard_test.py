"""Day-0 protocol experiments with independent clients and known payloads."""
from concurrent.futures import ThreadPoolExecutor
import subprocess
import unittest

from support import connect, until
from transfer import Peer, offer, read, save, LIMIT, CHUNK


class Clipboard(unittest.TestCase):
    def setUp(self):
        self.d = connect()
        self.addCleanup(self.d.close)

    def test_external_incoming(self):
        with subprocess.Popen(["xclip", "-quiet", "-in", "-selection", "clipboard"],
                              stdin=subprocess.PIPE, stderr=subprocess.DEVNULL) as source:
            try:
                data = b"x" * LIMIT
                source.stdin.write(data)
                source.stdin.close()
                until(lambda: self.d.get_selection_owner(self.d.intern_atom("CLIPBOARD")),
                      "external selection")
                result, chunks = read()
                self.assertTrue(result == data)
                self.assertGreater(chunks, 1)
            finally:
                source.terminate()

    def test_boundaries(self):
        for size in (256 * 1024 - 1, 256 * 1024, 256 * 1024 + 1, LIMIT - 1, LIMIT):
            data = b"x" * size
            with offer(data) as source:
                result, chunks = read()
                self.assertTrue(result == data)
                self.assertEqual(chunks, (size + CHUNK - 1) // CHUNK)
                external = subprocess.check_output(["xclip", "-selection", "clipboard", "-o"],
                                                   timeout=6)
                self.assertTrue(external == data)
                self.assertEqual(source.completed, 2)
        with self.assertRaises(ValueError):
            with offer(b"x" * (LIMIT + 1)):
                self.fail("oversize selection accepted")

    def test_targets(self):
        data = "café".encode()
        with offer(data):
            targets, _ = read("TARGETS")
            self.assertEqual({self.d.get_atom_name(x) for x in targets}, {
                "TARGETS", "TIMESTAMP", "UTF8_STRING", "TEXT", "STRING",
                "text/plain", "text/plain;charset=utf-8"})
            self.assertGreater(read("TIMESTAMP")[0][0], 0)
            for target in ["UTF8_STRING", "TEXT", "text/plain", "text/plain;charset=utf-8"]:
                self.assertTrue(read(target)[0] == data)
            self.assertTrue(read("STRING")[0] == data.decode().encode("latin1"))
            with self.assertRaises(LookupError):
                read("image/png")

    def test_owner_loss(self):
        for _ in range(5):
            with offer(b"old") as source:
                with offer(b"new"):
                    until(source.lost.is_set, "SelectionClear")
                    self.assertTrue(read()[0] == b"new")

    def test_stall_and_recovery(self):
        with offer(b"x" * 262144) as source:
            stalled = Peer()
            try:
                stalled.convert("UTF8_STRING")
                until(lambda: source.expired == 1, "timed out INCR sender")
                self.assertTrue(len(read()[0]) == 262144)
            finally:
                stalled.close()
        with offer(b"x" * 262144, stall=True):
            with self.assertRaises(TimeoutError):
                read(timeout=0.25)
        with offer(b"next"):
            self.assertTrue(read()[0] == b"next")

    def test_interrupted_incr(self):
        with offer(b"x" * LIMIT) as source:
            reader = Peer()
            try:
                reader.convert("UTF8_STRING")
                with offer(b"replacement"):
                    until(source.lost.is_set, "INCR loss")
                    self.assertFalse(source.pending)
                    self.assertEqual(source.completed, 0)
                    self.assertTrue(read()[0] == b"replacement")
            finally:
                reader.close()

    def test_concurrent(self):
        data = b"z" * LIMIT
        with offer(data), ThreadPoolExecutor(3) as pool:
            futures = [pool.submit(read) for _ in range(3)]
            for future in futures:
                self.assertTrue(future.result()[0] == data)

    def test_no_manager(self):
        with offer(b"gone"):
            self.assertFalse(save())
        with self.assertRaises(LookupError):
            read()

    def test_manager_handoff(self):
        with offer(b"", manager=True) as manager:
            with offer(b"saved") as source:
                self.assertTrue(save())
                until(source.lost.is_set, "manager ownership")
            self.assertTrue(read()[0] == b"saved")
            self.assertEqual(manager.completed, 1)
