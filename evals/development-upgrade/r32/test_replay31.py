"""Archive replay must not alter current papers, even during a concurrent import."""
from concurrent.futures import ThreadPoolExecutor
import unittest

import bootstrap32
import campaign31
from replay31 import archived_guides, m


class Isolation(unittest.TestCase):
    def test_concurrent_plan_and_capture(self):
        def assemble():
            from materials28 import PACKAGE
            args = ('gpt-example', 'codex-cli 0.178.0', 'a' * 40, '0' * 16, campaign31.BLOCKS)
            return campaign31.build(*args)[0], PACKAGE

        current, paths = assemble()
        with ThreadPoolExecutor(max_workers=1) as pool:
            with archived_guides():
                history, _ = assemble()
                self.assertNotEqual(history, current)
                concurrent, captured = pool.submit(assemble).result()
                self.assertEqual(concurrent, current)
        self.assertIs(captured, paths)
        self.assertEqual(captured['limits'].read_text(), paths['limits'].read_text())

    def test_nested_and_failed_replay_restore_live_input(self):
        name = 'limits'
        actual = m.base.PACKAGE[name].read_bytes()
        with self.assertRaisesRegex(ValueError, 'abort'):
            with archived_guides():
                previous = m.base.PACKAGE[name].read_bytes()
                with archived_guides():
                    self.assertEqual(m.base.PACKAGE[name].read_bytes(), previous)
                self.assertNotEqual(previous, actual)
                raise ValueError('abort')
        self.assertEqual(m.base.PACKAGE[name].read_bytes(), actual)
