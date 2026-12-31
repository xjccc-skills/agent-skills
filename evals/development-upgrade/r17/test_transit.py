from pathlib import Path
import tempfile
import unittest

from transit_cases import OWNERS, probes
from transit_project import Project, normalize
from accept17 import score

FIX = dict(departure="Math.max(0,planned+(delay ?? 0))",
           waitTime="Math.max(0, Math.ceil((departureSec-now)/60))",
           soon="!canceled && minutes > 0 && minutes <= 5",
           zones="abs(origin-destination)+1", fare="(120+(count-1)*75)//(2 if student else 1)",
           payable="max(0,price-(credit or 0))",
           showTrip="boardable && (group ?? 1)>0 && free >= (group ?? 1)",
           slack="None if arrival is None else onward-arrival-walk")


class Transit(unittest.TestCase):
    def test_starters_and_references(self):
        for task, owners in OWNERS.items():
            with self.subTest(task=task), tempfile.TemporaryDirectory() as tmp:
                p = Project(Path(tmp))
                initial = p.check(probes(task))
                failing = {r["target"] for r in initial if not r["passed"]}
                self.assertEqual(failing.intersection(owners), set(owners).intersection(FIX))
                self.assertEqual(score(p, task), dict(A="0000", B="0000", R="1100", T="0110")[task])
                p.write({k: normalize(k, "return " + FIX[k])[0] for k in owners if k in FIX})
                self.assertTrue(all(r["passed"] for r in p.check(probes(task))))
                self.assertEqual(score(p, task), "1111")
