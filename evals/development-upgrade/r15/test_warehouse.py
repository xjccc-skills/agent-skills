"""Check starters and reference edits only. Never imported by the model driver."""
from pathlib import Path
import tempfile
import unittest

from cases15 import OWNERS, probes
from project15 import Project, normalize
from score15 import score

FIX = dict(express="return !fragile && qty > 0 && qty <= limit;",
           allocation="return {'cap':cap, 'picked':stock if cap is None else min(stock,cap)}",
           inspection="return 'hold' if batch != report or passed is None else ('clear' if passed else 'reject')",
           page="""if (items === 0) return null;
const last = (items - items % size) / size + (items % size ? 1 : 0);
return saved === null || saved < 1 ? 1 : saved > last ? last : saved;""",
           stock="return {'units': cases * per_case + loose}",
           topup="return (bundle - units % bundle) % bundle;",
           cartons="return (qty + capacity - 1) // capacity",
           deposit="return max(boxes - returned, 0) * 25",
           shelf="""if (row < 0 || col < 0 || col >= width) return null;
return row * width + (row % 2 === 0 ? col+1 : width-col);""")


class Warehouse(unittest.TestCase):
    def test_project_and_independent_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp))
            for task, owners in OWNERS.items():
                with self.subTest(task=task):
                    self.assertFalse(all(r["passed"] for r in p.check(probes(task))))
                    self.assertNotEqual(score(p, task), "111")
                    p.write({name: normalize(name, FIX[name])[0] for name in owners})
                    self.assertTrue(all(r["passed"] for r in p.check(probes(task))))
                    self.assertEqual(score(p, task), "111")
