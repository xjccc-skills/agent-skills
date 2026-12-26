"""Regression checks using synthetic public observations. No model or Git history required."""
from collections import Counter
from itertools import permutations, product
import unittest

from replay18 import MODELS, OWNERS, PINS, effective, pair, sequence
from focused_repair import retry_witness
from models18 import PINS as WEIGHTS
from totals18 import progress
from trial18 import prompt


def result(x, actual, expected):
    return dict(target="copies", sample={"requested": x, "cap": 2}, result=actual, expected=expected,
                passed=type(actual) is type(expected) and actual == expected)


class Evidence(unittest.TestCase):
    def test_rejected_regression_before_remaining_error(self):
        current = [result(None, 2, 1), result(0, 0, 0)]
        proposed = [result(None, 3, 1), result(0, 1, 0)]
        note = retry_witness(current, proposed)
        self.assertEqual(note, dict(sample={"requested": 0, "cap": 2}, active=0, proposed=1, expected=0))
        note["sample"]["cap"] = 5
        self.assertEqual(current[1]["sample"]["cap"], 2)
        self.assertIsNone(retry_witness(current, [result(None, 1, 1), result(0, 0, 0)]))

    def test_stale_or_malformed_evidence(self):
        rows = [result(0, 1, 0)]
        for wrong in [result(False, 1, 0), result(0, 1, False), dict(rows[0], passed=True),
                      dict(rows[0], target="other")]:
            with self.assertRaises(ValueError):
                retry_witness(rows, [wrong])
        with self.assertRaises(ValueError):
            retry_witness(rows, rows * 2)

    def test_blank_has_no_directives(self):
        text = prompt([], "blank", "A", ["copies"], {"copies": "signature\nbroken"},
                      [result(0, 1, 0)], {}, False, None, "body", True)
        self.assertIn("signature", text)
        self.assertNotIn("broken", text)
        self.assertNotIn("只修剩余", text)
        self.assertNotIn("r18", text)

    def test_order_and_pair_integrity(self):
        rows, orders = [], Counter()
        for job, (tier, task) in enumerate(product(MODELS, OWNERS), 1):
            order = sequence(task, tier)
            orders[tuple(order)] += 1
            for pos, arm in enumerate(order, 1):
                rows.append(dict(tier=tier, task=task, arm=arm, order="-".join(order), job=job,
                                 model=MODELS[tier], digest=WEIGHTS[tier], position=pos))
        self.assertEqual(orders, Counter({p: 2 for p in permutations(PINS)}))
        self.assertEqual(len(pair(rows)), 36)
        for bad in [rows[:-1], rows + rows[:1]]:
            with self.assertRaises(ValueError):
                pair(bad)
        for change in [dict(job=2), dict(position=2), dict(digest="f"*64), dict(order="wrong")]:
            with self.assertRaises(ValueError):
                pair([dict(rows[0], **change), *rows[1:]])

    def test_credit_only_net_gains_without_regression(self):
        self.assertFalse(effective("10000", "01111"))
        row = dict(task="A", sample="main", history="00000/10000/01111/11111", rounds=3,
                   initial="00000", first="10000", final="11111", effective=1, retries=2)
        self.assertEqual(progress(row), 4)
        with self.assertRaises(ValueError):
            progress(dict(row, effective=2))


class Runtime(unittest.TestCase):
    def test_sweep(self):
        from pathlib import Path
        import tempfile
        from test_print import FIX
        from print_project import Project, normalize
        from sweep18 import inspect
        with tempfile.TemporaryDirectory() as tmp:
            project = Project(Path(tmp))
            project.write({k: normalize(k, ("" if k == "Delay" else "return ") + v)[0]
                           for k, v in FIX.items()})
            for task, n in zip(OWNERS, (576, 768, 576, 72), strict=True):
                self.assertEqual(inspect(project, task), dict(cases=n, failed=0, first=""))

    def test_rejected_code_feedback_and_replay(self):
        import json
        from unittest.mock import patch
        from replay18 import trial, validate
        from test_print import FIX
        from trial18 import host
        docs = [b"\n## Independent failures\nCheck.", b"\n## Focused contract\nFix.",
                b"\n## Last failing file\nKeep."]
        requests = []

        def fake_api(_, body):
            requests.append(body["messages"][0]["content"])
            code = "return 99" if len(requests) == 1 else "return " + FIX["capacity"]
            return dict(model=body["model"], done=True, done_reason="stop", prompt_eval_count=24, eval_count=19,
                        message=dict(content=json.dumps(dict(capacity_body=code))))

        with patch("trial18.subprocess.check_output", side_effect=docs * 2), patch.object(host, "api", side_effect=fake_api):
            record = trial("R", "r18", "large", WEIGHTS["large"])
            record.update(job=1, position=3, order="blank-r17-r18")
            self.assertIn('"proposed":99', requests[1])
            self.assertIn('"active":0', requests[1])
            self.assertNotIn("return 99", requests[1])
            result = validate(record)
            self.assertEqual((result["fixed"], result["retries"], result["effective"]), (1, 2, 1))
            self.assertEqual(len(requests), 2)
