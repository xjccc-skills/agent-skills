"""Offline controls for isolation, behavior changes, invalid responses and paired measurement."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cases16 import OWNERS, probes
from project16 import Project, ROOT, normalize
from file_repair import integrate, retain, strategy
from models16 import MODELS, PINS as DIGESTS, host
from test_library import FIX
from trial16 import PINS, trial
from verify16 import effective, pair, validate


class Selection(unittest.TestCase):
    def test_preserve_valid_sibling_on_partial_regression(self):
        initial = {"old": True, "new": False, "peer": False}
        def check(edits):
            return {"old": "b" not in edits, "new": "a" in edits, "peer": "b" in edits}
        self.assertEqual(integrate(initial, {"a": "A", "b": "B"}, check), {"a": "A"})
        self.assertFalse(retain(initial, check({"a": 1, "b": 2})))
        self.assertFalse(retain(initial, None))

    def test_pair_can_pass_when_either_alone_breaks_the_flow(self):
        initial = dict(flow=True, a=False, b=False)
        def check(edits):
            return dict(flow=len(edits) == 2, a="a" in edits, b="b" in edits)
        edits = dict(a="file A", b="file B")
        self.assertEqual(integrate(initial, edits, check), edits)
        with self.assertRaises(ValueError):
            integrate(initial, edits, lambda _: dict(flow=True))
        with self.assertRaises(ValueError):
            integrate(initial, dict(edits, c="C"), check)

    def test_format_change_only_supported_for_pure_results(self):
        self.assertEqual(strategy("behavior", False, supports_expression=True), "expression")
        self.assertEqual(strategy("behavior", True, supports_expression=True), "branches")
        self.assertEqual(strategy("compile", False, supports_expression=False), "body")
        self.assertFalse(effective("100", "011"))
        self.assertTrue(effective("010", "110"))

    def test_wire_type_is_not_truthiness(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp))
            p.write({"snapshot": normalize("snapshot", "return {'current':1}")[0]})
            with self.assertRaisesRegex(ValueError, "wire"):
                p.check(probes("C")[:1])


def fixture(args, **kwargs):
    roles = ("clean-code", "development-delivery", "development-team")
    name = roles[next(p.index(args[-1]) for p in PINS.values() if args[-1] in p)]
    return (ROOT / "evals/development-upgrade/r19/fixtures" / f"{name}.md").read_bytes()


class Replay(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("trial16.subprocess.check_output", side_effect=fixture))

    def fake(self, task, proposals, arm="r16"):
        answers = iter(proposals)
        def local(_, request):
            answer = next(answers)
            truncated = answer is None
            return dict(model=request["model"], done=True, done_reason="length" if truncated else "stop",
                        prompt_eval_count=15, eval_count=7, message=dict(content=host.encode(answer)))
        with patch.object(host, "api", side_effect=local):
            row = trial(task, arm, "small", DIGESTS["small"])
        return dict(row, job=16, position=1 if (arm == "r15") == (task in "ACS") else 2)

    def test_only_unresolved_file_reopens_and_changes_form(self):
        row = self.fake("R", [dict(overdue_body=FIX["overdue"], charge_body="raise ValueError('x')"),
                              dict(charge_expr="0 if waived else min(100, days*20)")])
        self.assertEqual(row["turns"][1]["stages"][0]["owners"], ["charge"])
        self.assertEqual(row["turns"][0]["files"]["overdue"], row["turns"][1]["files"]["overdue"])
        result = validate(row)
        self.assertEqual((result["first"], result["final"], result["effective"]), ("100", "111", 2))
        self.assertEqual((result["expressions"], result["rejected"], result["tokens"]), (1, 1, 44))

    def test_invalid_and_truncated_costs_retained(self):
        row = self.fake("B", [None, {"credit_expr": "max(minutes-idle,0)"}, {"reward_expr": "0"},
                              {"reward_body": FIX["reward"]}])
        result = validate(row)
        self.assertEqual((result["fixed"], result["truncated"], result["calls"], result["tokens"]), (1, 1, 4, 88))
        self.assertEqual(result["branches"], 1)

    def test_public_success_is_not_hidden_success(self):
        bad = "if minutes == 51:\n    return 0\n" + FIX["credit"]
        row = self.fake("B", [dict(credit_body=bad, reward_body=FIX["reward"])])
        result = validate(row)
        self.assertEqual((result["fixed"], result["false_pass"]), (0, 1))

    def test_actual_handoff(self):
        row = self.fake("T", [dict(locate_body=FIX["locate"]), dict(display_body=FIX["display"])])
        self.assertEqual(row["turns"][0]["stages"][1]["wire"], {"index": 3})
        self.assertEqual(row["stop"], "passed")

    def test_recheck_and_reuse_file_after_failed_integration(self):
        row = self.fake("T", [dict(locate_body="return {'index': page // span}"),
                              dict(display_body=FIX["display"]),
                              dict(locate_expr="{'index': (page-1)//span}")])
        first, second = row["turns"]
        self.assertEqual(first["stages"][1]["kept"], ["display"])
        self.assertEqual(first["receipts"], row["initial"])
        self.assertEqual(second["carried"], ["display"])
        self.assertEqual([s["owners"] for s in second["stages"]], [["locate"]])
        self.assertEqual((validate(row)["final"], row["stop"]), ("111", "passed"))

    def test_tampered_or_extra_record_fails(self):
        row = self.fake("B", [dict(credit_body=FIX["credit"], reward_body=FIX["reward"])], "r15")
        self.assertEqual(validate(row)["fixed"], 1)
        for calls in ([], row["calls"]*2, [dict(row["calls"][0], request="altered")]):
            with self.assertRaises((RuntimeError, ValueError)):
                validate(dict(row, calls=calls))
        row["turns"][0]["files"]["credit"] = "other"
        with self.assertRaises(ValueError):
            validate(row)

    def test_all_tasks_pair_and_use_identical_weights(self):
        rows = [dict(tier=t, task=k, arm=a, job=1+i*6+j, model=MODELS[t], digest=DIGESTS.get(t, "e"*64),
                     position=1 if (a == "r15") == (k in "ACS") else 2)
                for i, t in enumerate(MODELS) for j, k in enumerate(OWNERS) for a in PINS]
        self.assertEqual(len(pair(rows)), 36)
        for change in [dict(position=1), dict(digest="f"*64), dict(job=91)]:
            bad = deepcopy(rows)
            bad[-2].update(change)
            with self.assertRaises(ValueError):
                pair(bad)
        with self.assertRaises(ValueError):
            pair(rows[:-1])


class PostTrial(unittest.TestCase):
    def test_exact_percent_after_serialization(self):
        # The frozen grading suite missed this case on both arms. Keep it separate.
        from sweep16 import cases
        check = next(c for c in cases("S") if c[1] == dict(total=100, played=29))
        self.assertEqual(check[2], dict(remaining=71, percent=29))
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp))
            p.write({k: normalize(k, FIX[k])[0] for k in OWNERS["S"]})
            self.assertTrue(p.check([check])[0]["passed"])
            approx = "return Math.floor((played / total) * 100);"
            p.write({"progress": normalize("progress", approx)[0]})
            self.assertEqual(p.check([check])[0]["result"]["percent"], 28)

    def test_archived_pair_counts_and_costs(self):
        import csv
        from verify16 import HERE, archive, costs
        with (HERE / "summary.csv").open() as f:
            rows = list(csv.DictReader(f))
        records = archive()
        self.assertEqual(len(rows), len(records))
        for row, run in zip(rows, records, strict=True):
            for key in ("tier", "task", "arm", "model", "job", "position"):
                self.assertEqual(row[key], str(run[key]))
            for key, value in costs(run).items():
                self.assertEqual(row[key], str(value))
            self.assertEqual(int(row["missed"]), row["final"].count("0"))
            self.assertEqual(row["fixed"] == "1", row["stop"] == "passed" and row["final"] == "111")
