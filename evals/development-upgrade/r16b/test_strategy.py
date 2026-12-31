"""Small controls for the actual dispatcher, selection policy and scoring."""
from copy import deepcopy
from itertools import product
from unittest.mock import patch
import unittest

from solar_project import ROOT
from bounded_repair import plan, select
from experiment import PINS, OTHER, host, trial
from models16 import PINS as WEIGHTS
from replay import MODELS, ORDERS, OWNERS, effective, pair, validate
from test_monitor import FIX


class Strategy(unittest.TestCase):
    def test_observed_failure_and_stop(self):
        self.assertEqual(plan(None, None, 0, pure=True), "expression")
        self.assertEqual(plan("format", "expression", 1, pure=True), "body")
        self.assertEqual(plan("compile", "body", 1, pure=True), "expression")
        self.assertEqual(plan("behavior", "expression", 1, pure=True), "branches")
        self.assertEqual(plan("contract", "branches", 1, pure=False), "body")
        self.assertIsNone(plan("behavior", "branches", 2, pure=True))
        self.assertFalse(effective("1100", "0111"))
        self.assertTrue(effective("0100", "0111"))
        with self.assertRaises(ValueError):
            plan("behavior", "expression", True, pure=True)

    def test_keep_two_siblings_when_third_breaks_old_pass(self):
        before = dict(old=True, a=False, b=False, c=False)
        edits = dict(a="first", b="second", c="third")
        def test(x):
            return dict(old="c" not in x, a="a" in x, b="b" in x, c="c" in x)
        self.assertEqual(select(before, edits, test), dict(a="first", b="second"))
        self.assertEqual(select(before, edits, lambda _: None), {})
        with self.assertRaises(ValueError):
            select(before, edits, lambda _: dict(old=True))

    def test_bounded_and_never_accept_stale_evidence(self):
        requests = []
        def observe(edits):
            requests.append(edits)
            return dict(old=False, new=True)
        before = dict(old=True, new=False)
        self.assertEqual(select(before, dict.fromkeys("abcde", "ok"), observe), {})
        self.assertEqual(len(requests), 11)
        with self.assertRaises(ValueError):
            select(before, dict.fromkeys("abcdef", "x"), observe)

    def test_pairing_is_complete_and_directions_are_separate(self):
        runs = []
        for i, (tier, task, order) in enumerate(product(MODELS, OWNERS, ORDERS)):
            arms = list(PINS) if order == "forward" else list(reversed(PINS))
            for pos, arm in enumerate(arms, 1):
                runs.append(dict(tier=tier, model=MODELS[tier], task=task, order=order, arm=arm, position=pos,
                                 job=i+1, digest=WEIGHTS.get(tier, OTHER)))
        self.assertEqual(len(pair(runs)), 48)
        for mutation in [dict(position=2), dict(job=2), dict(order="reverse"), dict(digest="0"*64)]:
            bad = deepcopy(runs)
            bad[0].update(mutation)
            with self.assertRaises(ValueError):
                pair(bad)
        with self.assertRaises(ValueError):
            pair(runs[:-1])


def fixture(args, **kwargs):
    roles = ("clean-code", "development-delivery", "development-team")
    index = PINS["r16b"].index(args[-1])
    name = roles[index]
    return (ROOT / "evals/development-upgrade/r19/fixtures" / f"{name}.md").read_bytes()


class Driver(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("experiment.subprocess.check_output", side_effect=fixture))

    def fake(self, task, replies):
        answers = iter(replies)
        def respond(_, req):
            reply = next(answers)
            return dict(model=req["model"], prompt_eval_count=45, eval_count=12, done=True,
                        done_reason="stop" if reply else "length", message=dict(content=host.encode(reply)))
        with patch.object(host, "api", side_effect=respond):
            run = trial(task, "r16b", "other", OTHER)
        return dict(run, position=2, order="forward", job=123)

    def test_only_reopen_rejected_file(self):
        run = self.fake("B", [dict(delta_expr=FIX["delta"], blocks_expr="def bad():", excess_expr=FIX["excess"]),
                              dict(blocks_body="return " + FIX["blocks"])])
        stage, = run["turns"][1]["stages"]
        self.assertEqual((stage["owners"], stage["mode"]), (["blocks"], "body"))
        result = validate(run)
        self.assertEqual((result["history"], result["effective"], result["tokens"]), ("0000/1010/1111", 1, 114))
        for bad in [dict(run, calls=run["calls"][:-1]), dict(run, calls=run["calls"]*2)]:
            with self.assertRaises(ValueError):
                validate(bad)
        run["calls"][0]["request"] = "changed"
        with self.assertRaises(RuntimeError):
            validate(run)

    def test_no_third_request_for_repeated_failure(self):
        run = self.fake("B", [dict(delta_expr=FIX["delta"], blocks_expr="wh // 250", excess_expr=FIX["excess"]),
                              dict(blocks_body="return wh // 250")])
        self.assertEqual(run["stop"], "no_new_plan")
        self.assertEqual(run["suppressed"], ["blocks"])
        self.assertEqual(run["turns"][1]["stages"][0]["mode"], "branches")
        self.assertEqual(validate(run)["effective"], 0)

    def test_truncation_and_incomplete_hidden_checks(self):
        only_public = "return 0 if wh == 750 else " + FIX["blocks"]
        run = self.fake("B", [None, dict(delta_body="return " + FIX["delta"]),
                              dict(blocks_body=only_public), dict(excess_body="return " + FIX["excess"])])
        result = validate(run)
        self.assertEqual((result["false_pass"], result["fixed"], result["truncated"], result["tokens"]),
                         (1, 0, 1, 228))

    def test_same_round_cross_endpoints_and_wire(self):
        run = self.fake("T", [dict(valid_expr="sample is not None"), dict(accept_expr=FIX["accept"]),
                              dict(visible_expr="incomingValue or previous"), dict(valid_body="return "+FIX["valid"]),
                              dict(visible_body="return "+FIX["visible"])])
        stages = run["turns"][1]["stages"]
        self.assertEqual([s["owners"] for s in stages], [["valid"], ["visible"]])
        self.assertEqual(stages[-1]["wire"], {"validData": True})
        self.assertEqual(run["stop"], "passed")


class Supplement(unittest.TestCase):
    def test_all_reference_paths_and_precision(self):
        from pathlib import Path
        import tempfile
        from solar_project import Project, normalize
        from sweep import inspect
        with tempfile.TemporaryDirectory() as tmp:
            project = Project(Path(tmp))
            project.write({k: normalize(k, "return " + v)[0] for k, v in FIX.items()})
            for task in OWNERS:
                self.assertEqual(inspect(project, task)["failed"], 0)
            approx = "return capacity === 0 ? null : Math.min(100, Math.floor(stored/capacity*100));"
            project.write({"level": normalize("level", approx)[0]})
            self.assertGreater(inspect(project, "A")["failed"], 0)

    def test_real_late_callback_reads_live_state(self):
        from pathlib import Path
        import tempfile
        from solar_project import Project, normalize
        from solar_grade import race
        with tempfile.TemporaryDirectory() as tmp:
            project = Project(Path(tmp))
            project.write({k: normalize(k, "return " + FIX[k])[0] for k in OWNERS["T"]})
            delayed = [race(71, 0, False, [[True, True, 0], [True, False, 0], 7])]
            self.assertTrue(project.check(delayed)[0]["passed"])
            project.write({"accept": normalize("accept", "return validData;")[0]})
            self.assertEqual(project.check(delayed)[0]["result"][-1], 6)


class Reporting(unittest.TestCase):
    def test_two_small_steps_not_more_net_progress_than_one(self):
        from totals import progress
        row = dict(task="R", sample="repair", initial="0000", first="1100", final="1100",
                   history="0000/1100/1100", rounds=2, retries=2, effective=1)
        split = dict(row, first="1000", history="0000/1000/1100", effective=2)
        self.assertEqual(progress(row), 2)
        self.assertEqual(progress(split), 2)
        with self.assertRaises(ValueError):
            progress(dict(split, effective=1))
        self.assertEqual(progress(dict(split, task="B", sample="main", retries=1, effective=1)), 1)


class RetryExamples(unittest.TestCase):
    def test_add_one_opposite_direction_and_preserve_control(self):
        from bounded_repair import retry_examples
        from patch_feedback import contrast
        rows = [dict(target="percent", sample=dict(n=n), result=got, expected=want, passed=got == want)
                for n, got, want in [(21, 140, 100), (10, 66, 66), (22, 146, 100), (2, 12, 13), (3, None, 20)]]
        new = retry_examples(rows)
        self.assertEqual(new, contrast(rows) + [rows[3]])
        new[-1]["sample"]["n"] = 4
        self.assertEqual(rows[3]["sample"]["n"], 2)
        self.assertEqual(retry_examples(rows[1:2]), [])

    def test_do_not_confuse_zero_false_or_absence(self):
        from bounded_repair import retry_examples
        rows = [dict(target="blocked", sample=dict(n=n), result=got, expected=want, passed=False)
                for n, got, want in [(1, True, False), (2, False, True), (3, None, False)]]
        self.assertEqual(retry_examples(rows), rows)
        with self.assertRaises(ValueError):
            retry_examples([dict(rows[0]), dict(rows[1], target="other")])
