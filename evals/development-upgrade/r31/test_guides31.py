"""Verify production page delivery and two failure modes without model calls."""
import subprocess
import sys
from unittest import TestCase

import bootstrap31
import materials30 as materials
from grading27 import SCRIPT
from grading28 import assess
from paper import decode, encode
from records23 import unknown
from test_runner28 import answer


class Guides(TestCase):
    def test_first_attempt_includes_only_the_relevant_revised_pages(self):
        book = materials.Book(dict(tasks=materials.PILOT, stage="pilot", study="main", reader="local"))
        pages = {key: materials.base.PACKAGE[key].read_text(encoding="utf-8").strip()
                 for key in ("limits", "regression")}
        for key, text in pages.items():
            self.assertNotEqual(text, book.guides["W", key])
        for task, topic in (("plus-money2", "limits"), ("new-review2", "regression"),
                            ("plus-review3", "regression"), ("next-simple1", None)):
            for mode in ("fixed", "demand"):
                with self.subTest(task=task, mode=mode):
                    paper = book.opening(dict(arm="C", task=task, mode=mode))
                    for key, text in pages.items():
                        self.assertEqual(paper.text.count(text), int(key == topic))
                    if topic is None and mode == "demand":
                        self.assertEqual(paper.guide_bytes, 0)

    def test_expression_limits_count_repeated_subtrees_each_time(self):
        # One root, three operations with their operators, four names with loads.
        source = "x*x+x*x"
        for length, nodes, issue in ((7, 15, ""), (7, 14, "ast_limit"), (6, 15, "length_limit")):
            with self.subTest(length=length, nodes=nodes):
                result = subprocess.run([sys.executable, "-B", str(SCRIPT), "--characters", str(length),
                                         "--nodes", str(nodes)], input=source, text=True, capture_output=True)
                self.assertEqual(result.returncode, int(bool(issue)), result.stderr)
                report = decode(result.stdout)
                self.assertEqual(report["issue"], issue)
                if issue != "length_limit":
                    self.assertEqual(report["nodes"], 15)

    def test_old_outputs_cannot_support_a_ready_claim_for_the_current_code(self):
        for task, field in (("new-review2", "current"), ("plus-review3", "after")):
            with self.subTest(task=task):
                submission = decode(answer(task))
                body = submission["answer"]
                body[field] = body["before"]
                grade, _ = assess(task, unknown("ok", encode(submission)), None, [])
                self.assertTrue(grade.ready)
                self.assertFalse(grade.complete)
                self.assertEqual(grade.failed(""), ["hidden.evidence." + field])
