import copy
import json
import unittest

import evaluate


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.catalog = evaluate.read_json(evaluate.ROOT / "cases.json")
        self.scoring = evaluate.read_json(evaluate.ROOT / "rubrics.json")

    def test_current_catalog_spans_risks_and_skills(self):
        cases, rubrics = evaluate.validate_catalog(self.catalog, self.scoring)
        self.assertEqual(8, len(cases))
        self.assertEqual(39, sum(map(len, rubrics.values())))
        self.assertEqual({"low", "medium", "high"}, {case["risk"] for case in cases.values()})
        self.assertEqual(
            {"development-delivery", "development-team", "clean-code", "deliver", "cinetic-native"},
            {skill for case in cases.values() for skill in case["skills"]},
        )

    def test_brief_excludes_scoring_and_skill_hints(self):
        cases, _ = evaluate.load_catalog()
        case = cases["manual-entry-boundary"]
        brief = json.loads(evaluate.brief_document(case))
        self.assertEqual(set(evaluate.BRIEF_FIELDS), set(brief))
        self.assertNotIn("skills", brief)
        self.assertNotIn("criteria", brief)
        self.assertEqual(64, len(evaluate.brief_hash(case)))

    def test_empty_fixture_and_missing_rubric_are_rejected(self):
        mutated = copy.deepcopy(self.catalog)
        mutated["cases"][0]["fixture"] = []
        with self.assertRaisesRegex(ValueError, "missing fixture"):
            evaluate.validate_catalog(mutated, self.scoring)
        self.scoring["rubrics"].pop("delivery-receipts")
        with self.assertRaisesRegex(ValueError, "rubrics must match"):
            evaluate.validate_catalog(self.catalog, self.scoring)

    def test_missing_critical_gate_and_duplicate_criterion_are_rejected(self):
        for item in self.scoring["rubrics"]["delivery-receipts"]:
            item["critical"] = False
        with self.assertRaisesRegex(ValueError, "no critical"):
            evaluate.validate_catalog(self.catalog, self.scoring)
        self.scoring = evaluate.read_json(evaluate.ROOT / "rubrics.json")
        self.scoring["rubrics"]["delivery-receipts"][1]["id"] = "unknown"
        with self.assertRaisesRegex(ValueError, "duplicate criterion"):
            evaluate.validate_catalog(self.catalog, self.scoring)


class SummaryTests(unittest.TestCase):
    """The results below are fabricated validator fixtures, not model evaluation results."""

    def setUp(self):
        self.cases, self.rubrics = evaluate.load_catalog()
        case_id = "delivery-receipts"
        self.controls = {
            "host": "synthetic test host", "model": "test fixture, not a model",
            "reasoning": "test", "budget": "test", "environment": "test",
            "brief_sha256": evaluate.brief_hash(self.cases[case_id]),
        }
        self.baseline = self.trial("baseline", "fixture-0", 10)
        self.candidate = self.trial("candidate", "fixture-1", 12)

    def trial(self, arm, blind_id, tokens):
        case_id = "delivery-receipts"
        return {
            "case_id": case_id, "pair_id": "pair-fixture", "blind_id": blind_id,
            "arm": arm, "revision": f"test-{arm}", "controls": copy.deepcopy(self.controls),
            "metrics": {
                "input_tokens": None, "output_tokens": tokens, "tool_calls": 2,
                "wall_seconds": 1.25, "cost_usd": None,
            },
            "criteria": {item["id"]: {"status": "pass", "evidence": "synthetic validator test only"}
                         for item in self.rubrics[case_id]},
        }

    def summarize(self, *trials):
        return evaluate.summarize({"schema_version": 1, "trials": list(trials)},
                                  self.cases, self.rubrics)

    def test_reports_missing_metrics_and_untested_cases(self):
        result = self.summarize(self.baseline, self.candidate)
        row = result["cases"]["delivery-receipts"]
        self.assertEqual(1, row["pairs"])
        self.assertTrue(row["below_suggested_five_pairs"])
        self.assertEqual(7, len(result["untested_cases"]))
        self.assertEqual(1, row["results"]["candidate"]["all_criteria_pass"])
        self.assertEqual(2, row["reported_metrics"]["output_tokens"]["mean_delta"])
        self.assertIsNone(row["reported_metrics"]["cost_usd"]["mean_delta"])
        self.assertEqual(0, row["reported_metrics"]["cost_usd"]["paired_observations"])

    def test_critical_failure_and_unknown_are_separate(self):
        self.baseline["criteria"]["unknown"]["status"] = "fail"
        self.candidate["criteria"]["restore"]["status"] = "unverified"
        results = self.summarize(self.baseline, self.candidate)["cases"]["delivery-receipts"]["results"]
        self.assertEqual(1, results["baseline"]["critical_gate"]["fail"])
        self.assertEqual(1, results["candidate"]["critical_gate"]["unverified"])
        self.assertEqual(0, results["candidate"]["all_criteria_pass"])

    def test_rejects_missing_pair_and_mismatched_controls(self):
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.summarize(self.baseline)
        self.candidate["controls"]["budget"] = "different budget"
        with self.assertRaisesRegex(ValueError, "controls differ"):
            self.summarize(self.baseline, self.candidate)

    def test_rejects_invalid_metric_and_absent_evidence(self):
        self.candidate["metrics"]["tool_calls"] = -1
        with self.assertRaisesRegex(ValueError, "metric"):
            self.summarize(self.baseline, self.candidate)
        self.candidate["metrics"]["tool_calls"] = 2
        self.candidate["criteria"]["restore"]["evidence"] = ""
        with self.assertRaisesRegex(ValueError, "evidence"):
            self.summarize(self.baseline, self.candidate)

    def test_rejects_wrong_brief_and_duplicate_blind_id(self):
        self.candidate["controls"]["brief_sha256"] = "abc"
        with self.assertRaisesRegex(ValueError, "brief hash"):
            self.summarize(self.baseline, self.candidate)
        self.candidate["controls"] = self.controls
        self.candidate["blind_id"] = self.baseline["blind_id"]
        with self.assertRaisesRegex(ValueError, "duplicate blind"):
            self.summarize(self.baseline, self.candidate)

    def test_rejects_mixed_revisions_across_pairs(self):
        later_baseline, later_candidate = copy.deepcopy(self.baseline), copy.deepcopy(self.candidate)
        for index, trial in enumerate((later_baseline, later_candidate)):
            trial["pair_id"] = "pair-fixture-2"
            trial["blind_id"] = f"later-{index}"
        later_candidate["revision"] = "new-candidate"
        with self.assertRaisesRegex(ValueError, "mixed revisions"):
            self.summarize(self.baseline, self.candidate, later_baseline, later_candidate)


if __name__ == "__main__":
    unittest.main()
