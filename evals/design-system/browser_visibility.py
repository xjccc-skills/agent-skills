"""Real initial renders, without a model or stored user answers."""
import unittest

from playwright.sync_api import sync_playwright

from new_fixtures import fixture
from page_checks import measure, read_view
from render_page import capture


class Visibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        engine = cls.enterClassContext(sync_playwright())
        cls.browser = engine.chromium.launch(channel="chrome", chromium_sandbox=True)
        cls.addClassCleanup(cls.browser.close)

    def score(self, case, html):
        notes = []
        wide = capture(self.browser, html, case, "wide", None, read_view)
        result = capture(self.browser, html, case, "narrow", None, lambda p: measure(p, case, wide, notes))
        self.assertEqual(len(result), 10)
        return result, notes

    def test_decoration_covers_endpoint_only_on_narrow_load(self):
        # A pseudo-element intercepts no clicks. The endpoint is still in the DOM.
        # Cover the final two of five characters even when fallback glyphs are narrower than 1em.
        html = fixture("routes").replace("</style>", """
            @media(max-width:600px) {
              [data-testid=panel] {position:relative;width:max-content;font-size:24px}
              [data-testid=panel]::after {
                content:"";position:absolute;inset:0 0 0 60%;
                background:white;pointer-events:none
              }
            }</style>""")
        checks, notes = self.score("routes", html)
        self.assertFalse(checks["窄屏直开内容、布局与初始状态"])
        self.assertTrue(checks["宽屏直开内容、布局与初始状态"])
        self.assertTrue(any("窄屏直开 panel" in note and "遮挡" in note for note in notes))

    def test_overlay_can_leave_text_visible_and_block_button(self):
        html = """<style>button {position:relative} i {position:absolute;inset:0}</style>
            <button data-testid="reverse"><b>换向</b><i></i></button>
            <div style="position:relative;display:inline-block">
                <button data-testid="mode">操作</button><i style="opacity:0"></i>
            </div>"""
        def inspect(page):
            before = page.screenshot()
            view = read_view(page)
            self.assertEqual(before, page.screenshot())
            self.assertEqual(view.blocked, ("mode",))
            self.assertFalse(view.covered)
            self.assertTrue(view["reverse"].fits)
            self.assertEqual(page.evaluate("CSS.highlights.size + document.adoptedStyleSheets.length"), 0)
        capture(self.browser, html, "routes", "narrow", None, inspect)

    def test_clipped_hints_transparent_layers_and_offscreen_rows(self):
        html = """<div data-testid="panel">东港<span style="opacity:0"><b>灯塔</b></span>
            <i style="color:transparent">假站点</i>
            <b style="position:absolute;width:1px;height:1px;clip-path:inset(50%)">东港</b></div>
            <svg data-testid="diagram"><text x="1" y="20">松亭</text>
            <text x="1" y="40" fill="transparent">北泉</text><text x="1" y="60" fill="none">南泉</text></svg>
            <button data-testid="reverse" style="margin-top:120vh">换向</button>"""
        view = capture(self.browser, html, "routes", "narrow", None, read_view)
        self.assertEqual(view["panel"].text, "东港")
        self.assertEqual(view["diagram"].text, "松亭")
        self.assertTrue(view["panel"].fits and view["reverse"].fits)
        self.assertFalse(view.blocked or view.covered)
        html = fixture("mapkeys")
        for condition in ("!wet", "!stop", "wet || stop"):
            html = html.replace(f".hidden = {condition};", f".style.opacity = ({condition}) ? '0' : '1';")
        checks, notes = self.score("mapkeys", html)
        self.assertTrue(all(checks.values()), (checks, notes))

    def test_layout_copy_is_review_only(self):
        html = fixture("booking").replace("<main>", "<main><p>保存后，右侧结果才会更新。</p>")
        checks, notes = self.score("booking", html)
        self.assertTrue(all(checks.values()), checks)
        self.assertTrue(any("右侧指引" in note and "不扣分" in note for note in notes))

    def test_unit_must_be_visible_adjacent_and_not_another_control(self):
        html = """
        <p><span data-testid="a">2</span> 件</p>
        <p><span data-testid="b">2</span><span>人</span></p>
        <p><span data-testid="c">2</span><span style="opacity:0">元</span></p>
        <p><span data-testid="d">2</span><button>趟</button></p>
        <p><span data-testid="e">2</span><span style="margin-left:120px">元</span></p>
        <p><span data-testid="f">2</span><span data-testid="g">处</span></p>
        <p>元 <span data-testid="h">2</span></p>
        <p>元 <span data-testid="i">2</span> 件</p>
        <p><output data-testid="j" style="display:block;margin-bottom:16px">2</output> 趟</p>
        <p><span data-testid="k">2</span><span
          style="width:0;overflow:hidden;display:inline-block;vertical-align:bottom">件</span></p>
        <p><span data-testid="l">2</span><span
          style="height:0;overflow:hidden;display:inline-block;vertical-align:top">件</span></p>
        <p><span data-testid="m">2</span><span style="clip-path:inset(100%)">件</span></p>"""
        view = capture(self.browser, html, "cart", "narrow", None, read_view)
        self.assertEqual([view[k].adjacent for k in "abcdefhij"], ["件", "人", "", "", "", "", "元", "", "趟"])
        self.assertEqual([view[k].adjacent for k in "klm"], ["", "", ""])
