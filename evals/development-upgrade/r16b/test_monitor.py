from pathlib import Path
import tempfile
import unittest

from solar_cases import OWNERS, probes
from solar_project import Project, normalize
from solar_grade import score

FIX = dict(fresh="age !== null && age >= 0 && age <= ttl",
           level="capacity === 0 ? null : Math.min(100, Math.floor(100*stored/capacity))",
           low="freshData && percent !== null && percent < 20",
           delta="end if end < start else end-start", blocks="(wh+249)//250",
           excess="0 if quota is None else max(count-quota,0)",
           surplus="max(made-used-reserve,0)", exported="0 if paused else min(available,limit)",
           badge="exported > 0 && exported >= target", valid="not fault and sample is not None and 0 <= sample <= 1000",
           accept="validData && incoming > current", visible="accepted ? incomingValue : previous")


class Monitor(unittest.TestCase):
    def test_all_three_files_require_changes(self):
        for task, owners in OWNERS.items():
            with self.subTest(task=task), tempfile.TemporaryDirectory() as tmp:
                project = Project(Path(tmp))
                initial = project.check(probes(task))
                for owner in owners:
                    self.assertTrue(any(r["target"] == owner and not r["passed"] for r in initial))
                self.assertEqual(score(project, task), "0000")
                project.write({k: normalize(k, "return " + FIX[k])[0] for k in owners})
                self.assertTrue(all(r["passed"] for r in project.check(probes(task))))
                self.assertEqual(score(project, task), "1111")
