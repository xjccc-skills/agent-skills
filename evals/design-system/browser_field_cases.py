"""Exercise real keyboard and pointer input, recovery and layout changes in D7."""
import unittest

from playwright.sync_api import sync_playwright

from field_cases import TITLES
from field_fixtures import fixture
from page_checks import measure, read_view
from render_page import capture


class ProductPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = cls.enterClassContext(sync_playwright())
        cls.browser = engine.chromium.launch(channel="chrome", chromium_sandbox=True)
        cls.addClassCleanup(cls.browser.close)

    def inspect_case(self, case, html):
        wide = capture(self.browser, html, case, "wide", None, read_view)
        notes = []
        checks = capture(self.browser, html, case, "narrow", None,
                         lambda page: measure(page, case, wide, notes))
        self.assertEqual(len(checks), 10)
        self.assertTrue(all(type(value) is bool for value in checks.values()))
        return checks, notes

    def test_six_product_controls_pass_in_both_initial_layouts_and_after_resizing(self):
        for case in TITLES:
            with self.subTest(case=case):
                scores, notes = self.inspect_case(case, fixture(case))
                self.assertEqual([name for name, passed in scores.items() if not passed], [])
                self.assertEqual(notes, [])

    def test_stale_or_lost_state_fails_the_corresponding_action(self):
        examples = (
            ("scrapbook", "notes[current] = e.target.value", "notes[0] = e.target.value",
             "切回第一页草稿互不覆盖"),
            ("floatlist", "pending.push(historyItems.pop())", "historyItems.pop()", "撤销恢复重要项"),
            ("matchday", "filtered = !filtered", "filtered = !filtered; picks.clear()",
             "筛选隐藏待补行但保留其自选"),
            ("matchday", "暂无自选", "暂无自选，已选 4 场", "键盘清空后空态和禁用一致"),
            ("receipt", "'未保存'", "'未保存 · 海风 120 元'", "换票后清空缺失金额与原保存结果"),
            ("receipt", "tickets[i].join(' · ')", "tickets[i].slice(0,2).join(' · ') + ' · －' + tickets[i][2]",
             "回车保存纠正金额并清除错误"),
            ("receipt", "at(key).value = tickets[i][j]", "at(key).value = tickets[i][j] || at(key).value",
             "换票后清空缺失金额与原保存结果"),
            ("director", "retried = true", "retried = true; step = 0", "重试从创作继续且不能重复失败"),
            ("poster", "plain ? 0 : [0,3][index]", "0", "恢复图片后仍是正文并重算页码"),
        )
        for case, original, changed, check in examples:
            with self.subTest(case=case):
                html = fixture(case)
                self.assertEqual(html.count(original), 1)
                scores, notes = self.inspect_case(case, html.replace(original, changed))
                self.assertFalse(scores[check])
                self.assertTrue(any("首个未通过项" in note for note in notes))
