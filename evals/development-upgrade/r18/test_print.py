import tempfile
import unittest
from pathlib import Path

from print_cases import OWNERS, probes
from print_project import Project, normalize
from accept18 import score

INITIAL = dict(A="00000", B="00000", R="10110", T="11000")
FIX = dict(copies="Math.max(0, Math.min(requested ?? 1, cap))",
           sheets="Math.ceil(count / perSheet)", ink="pages ? pages * (color ? 4 : 1) + setup : 0",
           queueable="!paused && units > 0 && units <= stock",
           prints="images * (1 if sets is None else max(sets, 0))",
           subtotal="n * ((20 if matte else 15) - (3 if n >= 10 else 0))",
           discount="min(cents // 2, max(0, coupon or 0))",
           due="0 if void else max(0, cents - saved - max(prepaid, 0))",
           capacity="None if limit is None else max(0, (20 if limit < 0 else limit) - held)",
           Delay="number | null", publish="reply === latest && !failed && delay !== null && delay >= 0")


class Printing(unittest.TestCase):
    def test_baseline_and_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Project(Path(tmp))
            for task, names in OWNERS.items():
                self.assertEqual(score(project, task), INITIAL[task])
                project.write({k: normalize(k, ("" if k == "Delay" else "return ") + FIX[k])[0]
                               for k in names if k in FIX})
                self.assertTrue(all(x["passed"] for x in project.check(probes(task))))
                self.assertEqual(score(project, task), "11111")

    def test_types_and_parameter_assignment(self):
        for raw in ("string", "any", "number; alert(0)", "number | null; export type X = null"):
            with self.assertRaises(ValueError):
                normalize("Delay", raw)
        with tempfile.TemporaryDirectory() as tmp:
            project = Project(Path(tmp))
            for stmt, valid in [("cap = 2;", True), ("Math.abs = 2;", False), ("cap = Date.now();", False)]:
                project.write({"copies": normalize("copies", stmt+" return cap;")[0]})
                if valid:
                    self.assertEqual(project.run("copies", [dict(requested=1, cap=1)]), [2])
                else:
                    with self.assertRaises(ValueError):
                        project.run("copies", [dict(requested=1, cap=1)])
