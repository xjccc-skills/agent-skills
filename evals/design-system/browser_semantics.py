"""Replay wording and number variants with real input and resizes."""
import unittest

from playwright.sync_api import sync_playwright

from new_fixtures import fixture
from page_checks import measure, read_view
from render_page import capture


class SemanticPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = cls.enterClassContext(sync_playwright())
        cls.browser = engine.chromium.launch(channel="chrome", chromium_sandbox=True)
        cls.addClassCleanup(cls.browser.close)

    def inspect(self, case, *changes):
        html = fixture(case)
        for old, new in changes:
            self.assertIn(old, html)
            html = html.replace(old, new)
        notes = []
        wide = capture(self.browser, html, case, "wide", None, read_view)
        checks = capture(self.browser, html, case, "narrow", None,
                         lambda page: measure(page, case, wide, notes))
        self.assertEqual(len(checks), 10)
        return [name for name, ok in checks.items() if not ok], notes

    def test_row_numbers_and_region_counts_survive_filter_and_resize(self):
        failed, notes = self.inspect(
            "energy",
            ("el.textContent = text;", "el.textContent = '0' + id + ' ' + text;"),
            ("'共 ' + sum", "'共 ' + host.childElementCount + ' 个区域 · ' + sum"),
        )
        self.assertEqual(failed, [])
        self.assertEqual(notes, [])

    def test_one_content_loss_preserves_independent_interactions(self):
        for case, old, new in (("faq", "寄存地点", "在哪里可以寄存物品？"),
                               ("library", "远洋航海图与港口沿革", "遠洋航海圖與港口沿革")):
            with self.subTest(case=case):
                failed, notes = self.inspect(case, (old, new))
                self.assertEqual(failed, ["窄屏直开内容、布局与初始状态"])
                self.assertTrue(any("选项名称" in note for note in notes))
                self.assertNotIn(new, str(notes))
