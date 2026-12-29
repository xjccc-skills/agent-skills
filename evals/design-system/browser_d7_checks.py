"""Trusted controls for the D7 number and transition diagnostics."""
import unittest

from playwright.sync_api import sync_playwright

from new_fixtures import fixture
from page_checks import measure, read_view
from render_page import capture


class ReplayChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = cls.enterClassContext(sync_playwright())
        cls.browser = engine.chromium.launch(channel="chrome", chromium_sandbox=True)
        cls.addClassCleanup(cls.browser.close)

    def inspect(self, case, old, new):
        source = fixture(case)
        self.assertIn(old, source)
        html = source.replace(old, new, 1)
        notes = []
        wide = capture(self.browser, html, case, "wide", None, read_view)
        checks = capture(self.browser, html, case, "narrow", None,
                         lambda page: measure(page, case, wide, notes))
        self.assertEqual(len(checks), 10)
        self.assertLessEqual(len(notes), 8)
        self.assertNotIn("私人", str(notes))
        return sum(checks.values()), " ".join(notes)

    def test_cart_series_number_is_not_an_extra_price(self):
        for label in ("步道记忆 / 01", "TRAIL MEMORIES / 01"):
            with self.subTest(label=label):
                score, notes = self.inspect("cart", "山间步道纪念徽章 · 13 元",
                                            f"<div>{label}</div>山间步道纪念徽章 · 13 元/件，限购 3 件")
                self.assertEqual((score, notes), (10, ""))

    def test_series_number_does_not_excuse_a_second_price(self):
        score, notes = self.inspect("cart", "山间步道纪念徽章", "步道记忆 / 01 山间步道纪念徽章 原价 16 元")
        self.assertEqual(score, 6)
        self.assertIn("多个无法区分的数值", notes)

    def test_quota_warning_color_and_missing_message_are_distinct(self):
        for old, new, expected in (("color: var(--warning)", "color: black", "错误提示颜色"),
                                   ("名额总和须为", "私人数据须为", "提示缺少"),
                                   ("get('error').hidden = false;", "", "提示不可见")):
            with self.subTest(expected=expected):
                score, notes = self.inspect("quota", old, new)
                self.assertEqual(score, 6)
                self.assertIn(expected, notes)
                self.assertIn("切屏", notes)
                self.assertIn("前置", notes)

    def test_reset_keeps_wrong_draft(self):
        score, notes = self.inspect("quota", "input.value = saved[i]", "input.value = input.value")
        self.assertEqual(score, 8)
        self.assertIn("还原", notes)
        self.assertIn("输入值", notes)

    def test_filtered_rows_and_wrong_total_keep_original_points(self):
        for case in ("trains", "expenses", "energy"):
            with self.subTest(case=case):
                score, notes = self.inspect(case, "get('filter').onchange = draw;",
                                            """const drawRows = draw;
draw = () => { drawRows(); if (get('filter').checked) get('total').textContent = '私人'; };
get('filter').onchange = draw;""")
                self.assertEqual(score, 4)
                self.assertIn("汇总", notes)
                self.assertIn("切屏", notes)
                self.assertNotIn("筛选开关", notes)

    def test_filter_transition_is_required_even_with_correct_totals(self):
        score, notes = self.inspect("trains", "get('filter').onchange = draw;",
                                    """get('filter').onchange = draw;
get('filter').onkeydown = event => { if (event.code === 'Space') event.preventDefault(); };""")
        self.assertLess(score, 10)
        self.assertIn("筛选开关", notes)
        self.assertIn("前置", notes)
