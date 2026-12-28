"""Check the D5 paper, scoring and offline-demo contracts without a model."""
import unittest
from unittest.mock import Mock, patch

import new_cases as cases
import new_checks
from new_fixtures import fixture
import page_checks as browser
from render_page import document


class NewCases(unittest.TestCase):
    def test_independent_prompts_and_complete_registries(self):
        ids = cases.TITLES.keys()
        self.assertEqual(len(ids), 15)
        for mapping in (cases.GUIDES, cases.MARKERS, cases.INITIAL, cases.VIEWPORTS, new_checks._PATHS):
            self.assertEqual(mapping.keys(), ids)
        self.assertEqual(len({cases.task(case) for case in ids}), 15)
        for case in ids:
            with self.subTest(case=case):
                prompt = cases.task(case)
                self.assertIn(cases.TITLES[case], prompt)
                self.assertNotIn("<script", prompt)
                self.assertNotIn("data-testid", prompt)
                self.assertIn(cases.MARKERS[case], browser.instructions(case))
                self.assertTrue(cases.INITIAL[case])
                self.assertTrue(document(fixture(case)))

    def test_empty_page_fails_each_check_without_crashing(self):
        empty = browser._View({}, fits=True, unit=False, focus="", tokens={})
        with patch.object(browser, "_act", return_value=False), patch.object(browser, "_read", return_value=empty):
            for case in cases.TITLES:
                with self.subTest(case=case):
                    notes = []
                    scores = browser.measure(Mock(), case, empty, notes)
                    self.assertEqual(len(scores), 10)
                    self.assertTrue(all(v is False for v in scores.values()))
                    self.assertTrue(0 < len(notes) <= 8)

    def test_static_output_cannot_prove_transition_or_resize(self):
        fixed = browser._View({}, fits=True, unit=False, focus="", tokens={})
        flow = new_checks._Flow(Mock(), "reader", fixed, fixed, [])
        with patch.object(browser, "_act", return_value=True), patch.object(browser, "_read", return_value=fixed):
            flow.step("fake", "enlarge", lambda v: True)
            flow.resize(lambda v, wide: True)
        self.assertEqual(list(flow.checks.values()), [False, False, False])

    def test_equivalent_amounts_but_not_negatives_or_stale_totals(self):
        for text, correct in (("合计 13.00 元", True), ("-13 元", False), ("13 元 / 26 元", False)):
            with self.subTest(text=text):
                v = {"price": browser._Element(raw=text, fits=True)}
                self.assertIs(new_checks._amount(v, "price", 13, "元"), correct)
