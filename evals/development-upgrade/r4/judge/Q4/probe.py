import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import bank


class Check(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.active = self.root / "active.bin"
        (self.root / ".other.tmp").write_bytes(b"leave")
        self.replace = os.replace

    def snapshot(self):
        return {p.name: p.read_bytes() for p in self.root.iterdir()}

    def interrupted(self, old, error):
        if old is not None:
            self.active.write_bytes(old)
        before = self.snapshot()
        seen = []

        def stream():
            yield b"\x00" * 65536
            seen.append(bank.load(self.root))
            raise error("drop")

        with self.assertRaisesRegex(error, "drop"):
            bank.install(self.root, stream())
        self.assertEqual(seen, [old])
        self.assertEqual(bank.load(self.root), old)
        self.assertEqual(self.snapshot(), before)
        self.assertIsNone(bank.install(self.root, iter([b"ok", b"\xff"])))
        self.assertEqual(bank.load(self.root), b"ok\xff")
        self.assertEqual(self.snapshot(), {**before, "active.bin": b"ok\xff"})

    def test_prior(self):
        self.interrupted(b"last", OSError)

    def test_first(self):
        self.interrupted(None, OSError)

    def test_cancel(self):
        self.interrupted(b"last", KeyboardInterrupt)

    def test_switch(self):
        self.active.write_bytes(b"old")
        before = self.snapshot()
        seen = []

        def failure(src, dest, *args, **kwargs):
            seen.append((Path(src).resolve().parent, Path(dest).resolve(),
                         Path(src).read_bytes(), bank.load(self.root)))
            raise OSError("switch")

        # Also intercept an alias imported directly from os.
        targets = {key: failure for key, value in vars(bank).items()
                   if value is self.replace}
        with patch.dict(vars(bank), targets), patch.object(os, "replace", failure):
            with self.assertRaisesRegex(OSError, "switch"):
                bank.install(self.root, iter([b"a", b"b"]))
        self.assertEqual(seen, [(self.root.resolve(), self.active.resolve(), b"ab", b"old")])
        self.assertEqual(self.snapshot(), before)
        bank.install(self.root, iter([b"retry"]))
        self.assertEqual(bank.load(self.root), b"retry")
