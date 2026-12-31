"""Exercise real keyboard and pointer input, recovery and layout changes in D7."""
import unittest

from playwright.sync_api import sync_playwright

from field_cases import TITLES
from field_checks import _pending_count, _picks_match
from field_fixtures import fixture
from page_checks import measure, read_view
from render_page import capture


def split_total(unit):
    return (fixture("floatlist")
            .replace('<output data-testid="total"></output>',
                     f'<output>待完成 <span data-testid="total"></span>{unit}</output>')
            .replace("'待完成 ' + pending.length + ' 项'", "pending.length"))


def split_picks(*, hide_list):
    update = "document.getElementById('empty').hidden = picks.size > 0;"
    if hide_list:
        update += "at('picks').hidden = !picks.size;"
    return (fixture("matchday")
            .replace('<output data-testid="picks"></output>',
                     '<div><output data-testid="picks"></output></div><p id="empty">暂无自选</p>')
            .replace(" || '暂无自选';", "; " + update))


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

    def test_equivalent_totals_and_empty_state_containers(self):
        aside = (split_picks(hide_list=False)
                 .replace('<section data-testid="panel">', '<aside data-testid="panel">')
                 .replace("</section></main>", "</aside></main>"))
        for case, html in (
            ("floatlist", split_total(" 项")), ("floatlist", split_total("<b>项</b>")),
            ("matchday", split_picks(hide_list=True)), ("matchday", aside),
        ):
            with self.subTest(case=case):
                scores, notes = self.inspect_case(case, html)
                self.assertEqual((sum(scores.values()), notes), (10, []))

    def assert_panel(self, case, fragments, valid, expected):
        def inspect(page):
            panel = page.get_by_test_id("panel")
            for markup in fragments:
                with self.subTest(markup=markup):
                    panel.evaluate("(panel, html) => panel.innerHTML = html", markup)
                    self.assertIs(valid(read_view(page)), expected)

        capture(self.browser, fixture(case), case, "narrow", None, inspect)

    def test_split_count_accepts_unit_suffixes_but_not_unrelated_labels_or_a_second_number(self):
        count = '<span data-testid="total">2</span>'
        def valid(view):
            return _pending_count(view["total"], 2)

        accepted = [count + " <!--分隔--> 项待办", count + "<b>项未完成</b>", "<div>12</div>" + count + "项"]
        self.assert_panel("floatlist", accepted, valid, True)
        fragments = [count + unit for unit in (
            "", "件", "项目管理", "<button>项</button>", '<b style="opacity:0">项</b>',
            '<span style="margin-left:90px">项</span>', '<b style="clip-path:inset(100%)">项</b>',
        )]
        fragments.extend(["−" + count + "项", "1" + count + "项", "<b>12</b><!--分隔-->" + count + "项"])
        self.assert_panel("floatlist", fragments, valid, False)

    def test_split_list_needs_one_visible_empty_message_in_the_panel_and_no_old_names(self):
        empty = '<output data-testid="picks" hidden></output>'
        message = '<p>暂无自选</p>'
        fragments = (
            empty, message, empty + empty + message, empty + message + message,
            empty + '<p style="color:transparent">暂无自选</p>',
            empty + '<p style="height:0;overflow:hidden">暂无自选</p>',
            empty + "<p>暂无自选，已选 4 场</p>", empty + "<aside>暂无自选</aside>",
            empty + "<button>暂无自选</button>", empty + message + "<p>海港</p>",
            '<output data-testid="picks" hidden>海港</output>' + message,
        )
        self.assert_panel("matchday", fragments, lambda v: _picks_match(v, []), False)

    def test_covered_empty_message_cannot_pass_the_initial_layout(self):
        html = split_picks(hide_list=True).replace("</style>", """
            #empty {position:relative}
            #empty::after {content:"";position:absolute;inset:0;background:white;pointer-events:none}
            </style>""")
        scores, notes = self.inspect_case("matchday", html)
        self.assertFalse(scores["窄屏直开内容、布局与初始状态"])
        self.assertTrue(any("遮挡" in note for note in notes))

    def test_selection_requires_empty_message_to_disappear(self):
        html = split_picks(hide_list=False).replace("hidden = picks.size > 0", "hidden = false")
        scores, _ = self.inspect_case("matchday", html)
        self.assertTrue(scores["窄屏直开内容、布局与初始状态"])
        self.assertFalse(scores["先选第三队"])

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
