"""Reproduce the six published tasks without selecting a model or opening a client."""
import csv
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import r23
from booklet import topic
from grading23 import BOUNDARIES, assess, question
from materials23 import HERE, Materials, SUITES, TOPIC_PAGE, verify
from paper import encode
from test_grading23 import REFERENCES, mutate, submit
from test_host23 import START, MESSAGE, END


def reply(text):
    message = dict(MESSAGE, item=dict(MESSAGE["item"], text=text))
    return "\n".join(map(encode, [*START, message, END]))


class RetestTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "pair"
        self.log = self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))
        self.args = ["run", "--host", "codex", "--all", "--effort", "high", "--both",
                     "--retry", "--suite", "retest", "--out", str(self.out)]

    def test_manual_six_distinct_from_pilot(self):
        tasks = ["review2", "money2", "async2", "db2", "repo2", "proof2"]
        self.assertEqual(SUITES["retest"], tasks)
        self.assertEqual(SUITES["pilot"], [t[:-1] + "1" for t in tasks])
        r23.main(["prepare", "--suite", "retest", "--out", str(self.out)])
        plan, _, papers = verify(self.out)
        self.assertEqual(plan["config"]["tasks"], tasks)
        self.assertEqual(len(plan["trials"]), 18)
        for task in tasks:
            for arm in "ABC":
                self.assertIn(question(task), papers[task + arm].text)

    def test_published_guide_sizes_match_generated_papers(self):
        readme = (HERE / "README.md").read_text(encoding="utf-8")
        for suite, dynamic, label in [
            ("routing", False, "选读专项单卷的三个入口"),
            ("retest", False, "六题固定选页首答"),
            ("retest", True, "六题自主选页的选页阶段"),
            ("full", False, "24 题固定选页首答"),
            ("full", True, "24 题自主选页的选页阶段"),
        ]:
            tasks = SUITES[suite][:1] if suite == "routing" else SUITES[suite]
            docs = Materials(dict(tasks=tasks, dynamic=dynamic))
            sizes = [sum(docs.opening(t, arm).guide_bytes for t in tasks) for arm in "BC"]
            with self.subTest(label=label):
                self.assertIn(f"| {label} | {sizes[0]:,} | {sizes[1]:,} |", readme)

    def test_expression_note_agrees_with_evaluator(self):
        for task in SUITES["full"]:
            self.assertEqual("禁止 is True" in question(task), task in BOUNDARIES)
        for check in ("valid is not True", "valid is False"):
            grade, reason = assess("async2", mutate("async2", "evolve", "not valid", check))
            self.assertEqual((grade.status, reason), ("invalid", "expression"))
        grade, reason = assess("async2", mutate("async2", "evolve", "not valid", "valid == False"))
        self.assertTrue(grade.complete)
        self.assertEqual(reason, "")

    def test_one_catalog_two_studies_with_retry_budget_and_comparison(self):
        titles = {question(t).splitlines()[0]: t for t in SUITES["retest"]}

        def respond(args, prompt, diag):
            self.assertTrue((self.out / "dynamic" / "plan.json").exists())
            self.assertIn('model_reasoning_effort="high"', args)
            task, = [t for title, t in titles.items() if title in prompt]
            if "为当前工作选择资料" in prompt:
                return reply(encode(dict(pages=[TOPIC_PAGE[topic(task)]])))
            return reply(submit(REFERENCES[task]) if "上次答卷" in prompt else "{")

        with patch("r23.select", return_value=(["m1"], {})) as catalog, \
                patch("host23._codex_cli", side_effect=respond) as request:
            self.assertEqual(r23.main(self.args), 0)
            catalog.assert_called_once()
            self.assertEqual(request.call_count, 84)
            self.assertIn("36 trials, 84 maximum calls", self.log.getvalue())
            with self.assertRaises(FileExistsError):
                r23.main(self.args)
            self.assertEqual(request.call_count, 84)
        with (self.out / "dynamic" / "comparison.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 6)
        for row in rows:
            self.assertEqual((row["pairs"], row["fixed_complete"], row["dynamic_complete"]), ("6", "6", "6"))

    def test_bad_answer_does_not_skip_second_batch(self):
        with patch("r23.select", return_value=(["m1"], {})), \
                patch("host23._codex_cli", return_value=reply("{")) as request:
            self.assertEqual(r23.main(self.args), 1)
            # 36 fixed calls, 12 dynamic A calls and 12 unparseable selections.
            self.assertEqual(request.call_count, 60)
        for mode in ("fixed", "dynamic"):
            self.assertTrue((self.out / mode / "manifest.json").is_file())
        self.assertTrue((self.out / "dynamic" / "COMPARISON.md").is_file())

    def test_conflicting_flags_fail_before_discovery(self):
        with patch("r23.select") as catalog:
            with self.assertRaises(SystemExit):
                r23.main(self.args + ["--select-pages"])
            with self.assertRaises(SystemExit):
                r23.main(["run", "--host", "codex", "--all", "--suite", "routing",
                          "--both", "--out", str(self.out)])
            catalog.assert_not_called()
        self.assertFalse(self.out.exists())
