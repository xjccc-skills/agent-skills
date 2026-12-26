"""No inference. Verify the host using synthetic answers and real project entry points."""
from itertools import product
from unittest.mock import patch
import unittest

from transit_project import ROOT
from trial17 import host, trial
from focused_repair import examples, last_owner
from models17 import PINS as DIGESTS
from replay17 import MODELS, ORDERS, OWNERS, PINS, effective, pair, validate
from totals17 import group, progress
from test_transit import FIX


class Evidence(unittest.TestCase):
    def test_two_distinct_errors_and_a_control(self):
        rows = [dict(target="limit", sample=dict(n=a), result=b, expected=c, passed=b == c)
                for a, b, c in [(0, 4, 0), (1, 5, 0), (2, 1, 1), (3, 0, 1)]]
        chosen = examples(rows)
        self.assertEqual(chosen, [rows[0], rows[3], rows[2]])
        chosen[0]["sample"]["n"] = 7
        self.assertEqual(rows[0]["sample"]["n"], 0)
        self.assertEqual(examples(rows[2:3]), [])
        with self.assertRaises(ValueError):
            examples([dict(rows[0], passed=True)])
        with self.assertRaises(ValueError):
            examples([rows[0], dict(rows[1], target="wrong")])

    def test_null_zero_false_are_distinct(self):
        rows = [dict(target="value", sample=dict(n=n), result=1, expected=n, passed=False)
                for n in [False, 0, None]]
        self.assertIs(examples(rows)[1]["expected"], 0)
        with self.assertRaises(ValueError):
            examples([dict(rows[0], result=0, passed=True)])

    def test_last_owner_needs_local_failure(self):
        self.assertIsNone(last_owner({"a": [True], "b": [True]}))
        self.assertIsNone(last_owner({"a": [False], "b": [False]}))
        self.assertEqual(last_owner({"a": [True], "b": [True, False]}), "b")
        with self.assertRaises(ValueError):
            last_owner({"a": [], "b": [False]})

    def test_cross_pair_validation(self):
        runs = []
        for job, (tier, task, order) in enumerate(product(MODELS, OWNERS, ORDERS), 1):
            arms = list(PINS) if order == "forward" else list(reversed(PINS))
            for position, arm in enumerate(arms, 1):
                runs.append(dict(tier=tier, model=MODELS[tier], task=task, order=order, arm=arm, position=position,
                                 job=job, digest=DIGESTS.get(tier, "a"*64)))
        self.assertEqual(len(pair(runs)), 48)
        for mutation in [dict(position=2), dict(job=2), dict(order="reverse"), dict(digest="0"*64)]:
            with self.assertRaises(ValueError):
                pair([dict(runs[0], **mutation), *runs[1:]])
        with self.assertRaises(ValueError):
            pair(runs[:-1])

    def test_counts_include_first_round_only_on_repairs(self):
        item = dict(initial="0000", first="1000", final="1111", history="0000/1000/1111", rounds=2)
        self.assertEqual(progress(dict(item, sample="main", task="B", retries=1, effective=1)), 3)
        self.assertEqual(progress(dict(item, sample="repair", task="R", retries=2, effective=2)), 4)
        self.assertFalse(effective("1000", "0111"))
        with self.assertRaises(ValueError):
            progress(dict(item, sample="main", task="B", retries=1, effective=2))


def fixture(args, **kwargs):
    roles = ("clean-code", "development-delivery", "development-team")
    name = roles[PINS["r17"].index(args[-1])]
    return (ROOT / "evals/development-upgrade/r19/fixtures" / f"{name}.md").read_bytes()


class Driver(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("trial17.subprocess.check_output", side_effect=fixture))

    def fake(self, task, replies):
        self.prompts = []
        answers = iter(replies)
        def reply(_, request):
            self.prompts.append(request["messages"][0]["content"])
            answer = next(answers)
            return dict(model=request["model"], prompt_eval_count=65, eval_count=11, done=True,
                        done_reason="stop" if answer else "length", message=dict(content=host.encode(answer)))
        with patch.object(host, "api", side_effect=reply):
            run = trial(task, "r17", "strong", "a"*64)
        return dict(run, job=417, position=2, order="forward")

    def test_first_then_last_file_and_unit_cost(self):
        first = dict(zones_body="return "+FIX["zones"], fare_body="return count*75",
                     payable_body="return "+FIX["payable"])
        run = self.fake("B", [first, dict(fare_body="return "+FIX["fare"])])
        self.assertNotIn("destination - origin", self.prompts[0])
        self.assertNotIn("def zones", self.prompts[1])
        self.assertIn("count * 75", self.prompts[1])
        self.assertTrue(run["turns"][1]["stages"][0]["last"])
        result = validate(run)
        self.assertEqual((result["history"], result["tokens"], result["retry_tokens"]), ("0000/1010/1111", 152, 76))
        self.assertEqual((result["first_fixed"], result["fixed"], result["effective"]), (0, 1, 1))
        row = dict(result, net=progress(result), nanos=run["elapsed_ns"])
        failed = dict(row, fixed=0, task="A")
        self.assertEqual(group([row, failed], "all", "all", "all", "r17")["unit_tokens"], 304)
        self.assertEqual(group([failed], "all", "all", "all", "r17")["unit_tokens"], "")

    def test_cross_language_repair_preserves_siblings(self):
        run = self.fake("R", [dict(showTrip_body="return "+FIX["showTrip"]+";")])
        stage, = run["turns"][0]["stages"]
        self.assertEqual(stage["owners"], ["showTrip"])
        self.assertEqual(stage["wire"], {"free": 3, "boardable": True})
        self.assertTrue(stage["last"])
        result = validate(run)
        self.assertEqual((result["history"], result["retries"], result["effective"]), ("1100/1111", 1, 1))

    def test_truncated_cost_replay_and_tamper(self):
        run = self.fake("T", [None, dict(slack_expr=FIX["slack"])])
        result = validate(run)
        self.assertEqual((result["truncated"], result["tokens"], result["effective"]), (1, 152, 1))
        self.assertEqual(result["retry_tokens"], 152)
        with self.assertRaises(ValueError):
            validate(dict(run, calls=run["calls"][:1]))
        with self.assertRaises(ValueError):
            validate(dict(run, calls=run["calls"]*2))
        run["calls"][0]["request"] = "altered"
        with self.assertRaises(RuntimeError):
            validate(run)

    def test_the_public_project_cannot_certify_itself(self):
        bad = "if arrival == 61:\n    return 999\nreturn " + FIX["slack"]
        run = self.fake("T", [dict(slack_body=bad)])
        result = validate(run)
        self.assertEqual((result["false_pass"], result["fixed"], result["first_fixed"]), (1, 0, 0))


class AssignmentChecks(unittest.TestCase):
    def test_optional_scalar_write_is_local_and_type_checked(self):
        from assignment17 import ParameterProject, Project
        from transit_project import normalize
        from pathlib import Path
        import tempfile

        cases = [("showTrip", dict(boardable=True, free=1, group=None), True),
                 ("showTrip", dict(boardable=True, free=1, group=0), False)]
        code = "if (group === null) { group = 1; } return boardable && group > 0 && group <= free;"
        candidate = {"showTrip": normalize("showTrip", code)[0]}
        with tempfile.TemporaryDirectory() as tmp:
            project = Project(Path(tmp))
            project.write(candidate)
            with self.assertRaisesRegex(ValueError, "ExpressionStatement"):
                project.check(cases)
        with tempfile.TemporaryDirectory() as tmp:
            project = ParameterProject(Path(tmp))
            project.write(candidate)
            self.assertTrue(all(r["passed"] for r in project.check(cases)))
            for statement in ["group += 1;", "let k = 0; k = 2;", "group = false;",
                              "group = Math.round(0);", "group = (free = 1);"]:
                with self.subTest(statement=statement):
                    project.write({"showTrip": normalize("showTrip", statement+" return boardable;")[0]})
                    with self.assertRaises(ValueError):
                        project.check(cases)


class Boundaries(unittest.TestCase):
    def test_full_reference_grid(self):
        import tempfile
        from pathlib import Path
        from transit_project import Project, normalize
        from sweep17 import inspect
        with tempfile.TemporaryDirectory() as tmp:
            p = Project(Path(tmp))
            p.write({k: normalize(k, "return " + v)[0] for k, v in FIX.items()})
            for task, count in zip(OWNERS, (180, 240, 420, 360), strict=True):
                self.assertEqual(inspect(p, task), dict(cases=count, failed=0, first=""))


class StopRule(unittest.TestCase):
    def test_no_change_can_precede_real_repair(self):
        from stall17 import skipped
        row = dict(task="A", history="0000/1100/1100/1111", fixed=1, arm="r17", tier="test",
                   order="forward", job=1)
        call = dict(response=dict(prompt_eval_count=18, eval_count=3))
        turns = [dict(receipts=[value], end_call=n) for n, value in enumerate([2, 2, 4], 1)]
        run = dict(task="A", turns=turns, calls=[call]*3)
        result = skipped(run, row)
        self.assertEqual((result["fixed_lost"], result["net_lost"], result["tokens"]), (1, 2, 21))
        turns[1]["receipts"] = [3]
        self.assertIsNone(skipped(run, row))
