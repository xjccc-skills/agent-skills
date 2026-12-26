"""Check the bounded selection contract separately from model performance."""
import unittest
from unittest.mock import patch

from recovery9 import host, trial
from test_r9 import answer
from verify_recovery import validate


class Selection(unittest.TestCase):
    def setUp(self):
        git = patch("recovery9.subprocess.check_output", return_value=b"fixture")
        git.start()
        self.addCleanup(git.stop)

    def simulate(self, task, arm, fields):
        replies = [answer("") for _ in range(2)]
        for reply in replies:
            reply["message"]["content"] = host.encode(fields)
        with patch.object(host, "api", side_effect=replies):
            return dict(trial(task, arm), job=81)

    def test_reference_and_negative_controls(self):
        for task, cond, new, old, default in [
            ("H", "done and seq > 10", "mark", "base", -1),
            ("D", "armed and errors == 0", "pending", "stored", 50),
            ("F", "verified and age <= 30", "fresh", "saved", -2),
        ]:
            fields = dict(when=cond, incoming=new, prior=old, default=default)
            with self.subTest(task=task):
                good = self.simulate(task, "parts", fields)
                self.assertEqual(validate(good)["fixed"], 1)
                for change in [dict(incoming=old, prior=new), dict(when="True"), dict(default=0),
                               dict(when="False"), dict(when="wrong = 1")]:
                    bad = self.simulate(task, "parts", {**fields, **change})
                    self.assertEqual(validate(bad)["fixed"], 0)

    def test_transfer_direct_expression(self):
        expr = "fresh if verified and age <= 30 and fresh is not None else saved if saved is not None else -2"
        record = self.simulate("F", "r9", dict(write=expr))
        self.assertEqual(validate(record)["final"], "111")
