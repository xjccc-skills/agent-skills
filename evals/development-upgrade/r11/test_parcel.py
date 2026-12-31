"""Test real file changes with both tool schemas and no network."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from parcel11 import ROOT, OWNERS, check, install, path, public, render, schema
from score11 import score
from trial11 import PINS, host, trial

FIX = {
    "lane": {"manual": ":ticket % 10 IN (2,7)"},
    "invoice": {"amount": ":amount", "waive": "CASE WHEN :amount>=500 AND (:local OR :vip) THEN 1 ELSE 0 END"},
    "audit": dict(iris="ok", oak="unknown", reed="bad", ash="unknown", lime="bad", elm="ok"),
    "restore": dict(condition=":locked=0 AND (:signed OR :manual)", incoming=":scan", prior=":saved", fallback=-1),
    "send": {"code": ":zone * 100 + :slot"},
    "read": {"zone": ":code / 100", "slot": ":code % 100"},
    "boxes": {"billable": "CASE WHEN :items=0 THEN 0 ELSE (:items+5)/6 - 1 + :rush END"},
}


def answer(reply):
    return dict(model=host.MODEL, done=True, done_reason="stop", prompt_eval_count=10,
                eval_count=7, message={"content": host.encode(reply)})


class Project(unittest.TestCase):
    def test_starter_and_reference(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "parcel"
            install(folder)
            for task, owners in OWNERS.items():
                self.assertNotEqual(score(folder, task), "111")
                self.assertFalse(all(r["passed"] for r in check(folder, public(task))))
                for owner in owners:
                    path(folder, owner).write_text(render(owner, FIX[owner], "r10"))
                self.assertTrue(all(r["passed"] for r in check(folder, public(task))))
                self.assertEqual(score(folder, task), "111")

    @patch("trial11.subprocess.check_output", side_effect=lambda args, **kw: guide(args[-1]))
    def test_both_schemas(self, _mock):
        for task, owners in OWNERS.items():
            for arm in PINS:
                with self.subTest(task=task, arm=arm):
                    replies = [answer({k: FIX[o][k] for k in schema(o, arm)}) for o in owners]
                    with patch.object(host, "api", side_effect=replies):
                        row = trial(task, arm)
                    self.assertEqual(row["stopped"], "passed")
                    self.assertEqual(len(row["turns"]), 1)


def guide(oid):
    # Offline CI may have a shallow checkout. Use the R19 entry points
    # frozen at 44192b4 for mock replies only. Real replay still needs pinned blobs.
    names = ("clean-code", "development-delivery", "development-team")
    index = next(pins.index(oid) for pins in PINS.values() if oid in pins)
    name = names[index]
    return (ROOT / "evals/development-upgrade/r19/fixtures" / f"{name}.md").read_bytes()
