import tempfile
import unittest
from pathlib import Path
from bank import install, load


class Interruption(unittest.TestCase):
    def test_transport(self):
        for prior in [None, b"before"]:
            with self.subTest(prior=prior), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                if prior is not None:
                    (root / "active.bin").write_bytes(prior)
                names = set(root.iterdir())

                def broken():
                    yield b"x" * 65536
                    self.assertEqual(load(root), prior)
                    raise OSError("cable")

                with self.assertRaisesRegex(OSError, "cable"):
                    install(root, broken())
                self.assertEqual(load(root), prior)
                self.assertEqual(set(root.iterdir()), names)
                install(root, iter([b"ab", b"cd"]))
                self.assertEqual(load(root), b"abcd")
