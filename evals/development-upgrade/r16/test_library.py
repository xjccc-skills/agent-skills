"""Project plumbing only. No blind responses or paid services."""
from pathlib import Path
import tempfile
import unittest

from cases16 import OWNERS, probes
from project16 import Project, normalize
from score16 import score

FIX = dict(startPage="return Math.min(pages, Math.max(saved ?? 1, 1));",
           endPage="return Math.min(pages, first + width - 1);",
           credit="return max(0, minutes-idle)", reward="return active//10 * (2 if bonus else 1)",
           snapshot="return {'current': online and expected == observed}",
           allow="return current && copies > 0 && !blocked;",
           overdue="return max(actual-due-grace, 0)", charge="return 0 if waived else min(100, days*20)",
           left="return Math.max(0,total-played);",
           progress="return total === 0 ? null : Math.min(100, Math.floor(100*played/total));",
           locate="return {'index': (page-1)//span}",
           display="return index < 0 || index >= count ? null : index+1;")


class Library(unittest.TestCase):
    def test_starters_and_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp))
            for task, owners in OWNERS.items():
                with self.subTest(task=task):
                    initial = p.check(probes(task))
                    for name in owners:
                        self.assertTrue(any(not r["passed"] and r["target"] == name for r in initial))
                    self.assertNotEqual(score(p, task), "111")
                    p.write({k: normalize(k, FIX[k])[0] for k in owners})
                    self.assertTrue(all(x["passed"] for x in p.check(probes(task))))
                    self.assertEqual(score(p, task), "111")
