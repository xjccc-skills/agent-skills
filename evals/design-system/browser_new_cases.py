"""All 15 D5 positive controls and representative counterexamples in independent contexts."""
from pathlib import Path
import struct
import tempfile
import unittest

from playwright.sync_api import sync_playwright

from new_cases import TITLES, VIEWPORTS
from new_fixtures import fixture
from page_checks import measure, read_view
from render_page import capture


class NewPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = cls.enterClassContext(sync_playwright())
        cls.browser = engine.chromium.launch(channel="chrome", chromium_sandbox=True)
        cls.addClassCleanup(cls.browser.close)

    def inspect_case(self, case, html):
        notes = []
        with tempfile.TemporaryDirectory() as folder:
            narrow, wide = (Path(folder) / name for name in ("narrow.png", "wide.png"))
            direct = capture(self.browser, html, case, "wide", wide, read_view)
            checks = capture(self.browser, html, case, "narrow", narrow,
                             lambda page: measure(page, case, direct, notes))
            self.assertEqual(len(checks), 10)
            self.assertTrue(all(type(value) is bool for value in checks.values()))
            for shot, size in zip((narrow, wide), VIEWPORTS[case], strict=True):
                self.assertEqual(struct.unpack(">II", shot.read_bytes()[16:24]), size)
        return checks, notes

    def test_each_new_task_reaches_ten_with_two_fresh_viewports(self):
        for case in TITLES:
            with self.subTest(case=case):
                checks, notes = self.inspect_case(case, fixture(case))
                self.assertEqual([name for name, value in checks.items() if not value], [])
                self.assertEqual(notes, [])
        print("15 new D5 tasks, 150 checks, 30 independent viewport screenshots")

    def test_equivalent_numbers_and_visible_svg_labels(self):
        svg = fixture("mapkeys")
        start = svg.index('<div data-testid="diagram"')
        end = svg.index('</div><output', start) + len("</div>")
        svg = svg[:start] + """<svg data-testid="diagram" width="180" height="120">
            <text id="north" y="24">北泉</text><text id="east" y="48">松亭</text>
            <text id="south" y="72">南泉</text><text id="none" y="96">未选图层</text>
            </svg>""" + svg[end:]
        for condition in ("!wet", "!stop", "wet || stop"):
            svg = svg.replace(f".hidden = {condition};", f".style.display = ({condition}) ? 'none' : '';")
        for case, page in (("mapkeys", svg), ("quota", fixture("quota").replace("join(' / ')", "join(' ')")),
                           ("cart", fixture("cart").replace("13 元", "13.00 元"))):
            with self.subTest(case=case):
                self.assertNotEqual(page, fixture(case))
                checks, _ = self.inspect_case(case, page)
                self.assertTrue(all(checks.values()), checks)

    def test_broken_states_are_not_credited(self):
        examples = (
            ("routes", ".reverse().join('至')", ".join('至')", "当前线路换向"),
            ("energy", "n <= 10", "n < 10", "筛选时恢复原模式并更新结果"),
            ("booking", "values[1] > values[0]", "values[1] >= values[0]", "保存失败保留草稿并显示错误"),
            ("cart", "quantity === 3", "quantity === 4", "回车加到限购数并禁用加号"),
            ("cart", "13 元", "113 元", "窄屏直开内容、布局与初始状态"),
            ("quota", "saved.join(' / ')", "'-' + saved.join(' / ')", "窄屏直开内容、布局与初始状态"),
            ("mapkeys", "grid-area: 1 / 2", "grid-area: 1 / 1", "宽屏直开内容、布局与初始状态"),
            ("reader", "'20px'", "'19px'", "点击放大正文到20px且标题不变"),
            ("edition", "get(lang).parentNode.prepend(get(lang));", "", "空格启用双语英文在上"),
        )
        for case, original, changed, expected in examples:
            with self.subTest(case=case):
                html = fixture(case)
                self.assertIn(original, html)
                scores, notes = self.inspect_case(case, html.replace(original, changed))
                self.assertFalse(scores[expected])
                self.assertTrue(any("首个未通过项" in note for note in notes))
