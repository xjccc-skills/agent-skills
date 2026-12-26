import tempfile
from pathlib import Path
import unittest
from station import OWNERS, probes
from workspace19 import Project, normalize
from accept19 import score

FIX = dict(target="Math.max(0, Math.min(request ?? capacity, capacity))",
           deficit="Math.max(0, goal - Math.max(0, stored))",
           duration="Math.ceil(need / rate)",
           fits="!offline && minutes > 0 && minutes <= window",
           usage="0 if end is None else max(0, end - start)",
           energy="8 * units + 3 * max(0, units - 5) if peak else 6 * units",
           parking="2 * max(0, idle - (5 if grace is None else max(0, grace)))",
           balance="max(0, charge - max(0, credit)) + fee")


class Station(unittest.TestCase):
    def test_all_files_start_broken(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp))
            for task, names in OWNERS.items():
                self.assertEqual(score(p, task), "00000")
                self.assertTrue(set(names) <= {x["target"] for x in p.check(probes(task)) if not x["passed"]})
                p.write({k: normalize(k, "return " + FIX[k])[0] for k in names})
                self.assertTrue(all(x["passed"] for x in p.check(probes(task))))
                self.assertEqual(score(p, task), "11111")

    def test_extra_inputs_on_reference(self):
        from sweep19 import inspect
        with tempfile.TemporaryDirectory() as tmp:
            project = Project(Path(tmp))
            project.write({k: normalize(k, "return "+v)[0] for k, v in FIX.items()})
            self.assertEqual(inspect(project, "A"), dict(cases=720, failed=0, first=""))
            self.assertEqual(inspect(project, "B"), dict(cases=960, failed=0, first=""))
