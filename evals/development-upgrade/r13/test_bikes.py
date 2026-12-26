"""Run both real applications against broken files and independent reference edits."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from project13 import OWNERS, Project, ROOT, source
from cases13 import probes
from score13 import score
from trial13 import PINS, host, restore, trial

FIX = dict(night="return minute >= 1320 || minute < 360;",
           invoice='return {"paid": paid, "due": max(0, total - (paid or 0))}',
           health='if build != observed or not online or unlocked is None:\n    return "unknown"\nreturn "ok" if unlocked else "error"',
           resume="if (!synced) return saved;\nreturn deleted ? null : queued ?? saved;",
           feed='return {"ready": max(0, parked - service)}',
           badge="return demand > 0 && ready >= demand;",
           rate="return price // 2 if junior else price", reward="return points // 5 * 3")


def response(data):
    return dict(model=host.MODEL, done=True, done_reason="stop", prompt_eval_count=11, eval_count=8,
                message={"content": host.encode(data)})


def fixture(args, **kwargs):
    roles = ("clean-code", "development-delivery", "development-team")
    name = roles[next(pins.index(args[-1]) for pins in PINS.values() if args[-1] in pins)]
    return (ROOT / "evals/development-upgrade/r19/fixtures" / f"{name}.md").read_bytes()


def reference(task, arm):
    def api(_, request):
        return response({k: FIX[k] for k in request["format"]["required"]})
    with patch.object(host, "api", side_effect=api):
        return trial(task, arm)


class ProjectTests(unittest.TestCase):
    def test_starters_and_reference_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Project(Path(tmp), True)
            for task, owners in OWNERS.items():
                with self.subTest(task=task):
                    self.assertNotEqual(score(project, task), "111")
                    self.assertFalse(all(r["passed"] for r in project.check(task, probes(task))))
                    restore(project, {o: source(o, FIX[o]) for o in owners})
                    self.assertTrue(all(r["passed"] for r in project.check(task, probes(task))))
                    self.assertEqual(score(project, task), "111")

    @patch("trial13.subprocess.check_output", side_effect=fixture)
    def test_partial_patch_progress(self, _fixture):
        for arm, attempts in (("r12", 2), ("r13", 1)):
            row = reference("R", arm)
            self.assertEqual(row["stop"], "passed")
            self.assertEqual(len(row["calls"]), attempts)
