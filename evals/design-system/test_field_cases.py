"""Check product briefs, automatic controls and incomplete answers without a browser."""
import unittest
from unittest.mock import Mock, patch

import field_cases as cases
import field_checks
from field_fixtures import fixture
import page_checks as browser
from render_page import document


class ProductCases(unittest.TestCase):
    def test_total_requires_one_unsigned_count_and_one_visible_unit(self):
        for raw, adjacent, fits, ok in (
            ("待完成 2 项", "", True, True), ("2", "项", True, True), ("待完成 2", "项", True, True),
            ("2", "", True, False), ("2", "件", True, False), ("2 项", "项", True, False),
            ("2", "项", False, False), ("2 件", "项", True, False), ("1", "项", True, False),
            ("12", "项", True, False), ("2.2", "项", True, False), ("－2", "项", True, False),
            ("完成 1，剩 2", "项", True, False), ("-2 项", "", True, False), ("2 项目管理", "", True, False),
        ):
            with self.subTest(raw=raw, adjacent=adjacent, fits=fits):
                total = browser._Element(raw=raw, adjacent=adjacent, fits=fits)
                self.assertIs(field_checks._pending_count(total, 2), ok)

    def test_six_distinct_briefs_without_examples_or_answer_keys(self):
        ids = cases.TITLES.keys()
        self.assertEqual(set(ids), {"scrapbook", "floatlist", "matchday", "receipt", "director", "poster"})
        self.assertEqual(len({cases.task(case) for case in ids}), 6)
        for registry in (cases.GUIDES, cases.MARKERS, cases.INITIAL, cases.VIEWPORTS, field_checks._PATHS):
            self.assertEqual(registry.keys(), ids)
        for case in ids:
            with self.subTest(case=case):
                prompt = cases.task(case)
                self.assertIn(cases.TITLES[case], prompt)
                self.assertNotIn("<script", prompt)
                self.assertNotIn("data-testid", prompt)
                self.assertIn(cases.MARKERS[case], browser.instructions(case))
                self.assertTrue(document(fixture(case)))
                self.assertEqual(browser.VIEWPORTS[case], cases.VIEWPORTS[case])

    def test_empty_answer_has_no_transition_or_resize_credit(self):
        empty = browser._View({}, fits=True, unit=False, focus="", tokens={})
        with patch.object(browser, "_act", return_value=False), patch.object(browser, "_read", return_value=empty):
            for case in cases.TITLES:
                with self.subTest(case=case):
                    notes = []
                    scores = browser.measure(Mock(), case, empty, notes)
                    self.assertEqual(len(scores), 10)
                    self.assertTrue(all(result is False for result in scores.values()))
                    self.assertTrue(0 < len(notes) <= 8)

    def test_director_count_is_not_a_substring_of_another_total(self):
        source = browser._Element(raw="沿海慢行 118 张", fits=True, right=120, bottom=80)
        elements = {
            "source": source, "panel": browser._Element(fits=True, top=100),
            "stage": browser._Element(raw="识图", fits=True),
            "progress": browser._Element(raw="20%", fits=True),
            "advance": browser._Element(fits=True, colors="rgb(18, 95, 85)"),
            "pause": browser._Element(fits=True),
        }
        view = browser._View(elements, fits=True, unit=False, focus="", tokens={"action": "#125f55"})
        with patch.object(browser, "_act", return_value=False), patch.object(browser, "_read", return_value=view):
            scores = field_checks.measure(Mock(), "director", view, view, [])
            self.assertFalse(scores["窄屏直开内容、布局与初始状态"])

    def test_receipt_saved_result_needs_one_positive_price_and_the_right_ticket(self):
        for text, ok in (
            ("海风·2026-10-01·120元", True), ("海风2026-10-01金额￥120.00元", True),
            ("海风·2026-10-01·－120元", False), ("海风·2026-10-01·.120元", False),
            ("海风·2026-10-01·．120元", False), ("海风·2026-10-01·−¥120元", False),
            ("海风·2026-10-01·￥-120元", False), ("海风·2026-10-01·120元86元", False),
            ("山茶·2026-10-01·120元", False), ("海风·2026-10-02·120元", False),
            ("未保存海风·2026-10-01·120元", False),
        ):
            with self.subTest(text=text):
                self.assertIs(field_checks._saved_receipt(text, "海风", "2026-10-01", "120"), ok)
