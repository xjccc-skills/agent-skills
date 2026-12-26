from pathlib import Path
import tempfile
import unittest

from cases14 import OWNERS, probes
from project14 import Project, normalize
from score14 import score


FIX = dict(active="return !muted && tick >= start && tick < end;",
           remaining="return {'total': total, 'left': None if total is None else max(total-done, 0)}",
           verdict="return 'unknown' if revision != checked or not clips else ('bad' if errors else 'good')",
           seek="return !finished && mark !== null && mark >= 0 && mark < length ? mark : null;",
           meter="return {'seconds': (ms+999)//1000}",
           excess="return cap !== null && seconds > cap ? seconds - cap : 0;",
           lower="return ms * fps // 1000", upper="return (ms * fps + 999) // 1000",
           rotate="return count === 0 ? null : ((index+offset)%count+count)%count;")


class Editor(unittest.TestCase):
    def test_public_and_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp))
            for task, owners in OWNERS.items():
                with self.subTest(task=task):
                    self.assertFalse(all(r["passed"] for r in p.check(probes(task))))
                    self.assertNotEqual(score(p, task), "111")
                    p.write({name: normalize(name, FIX[name])[0] for name in owners})
                    self.assertTrue(all(r["passed"] for r in p.check(probes(task))))
                    self.assertEqual(score(p, task), "111")
