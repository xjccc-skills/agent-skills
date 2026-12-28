"""Exercise form events and clipped assistive text through the real offline renderer."""
from pathlib import Path
import unittest

from playwright.sync_api import sync_playwright

from page_checks import measure, read_view
from render_page import capture


_HINT = "position:absolute;width:1px;height:1px;overflow:hidden;white-space:nowrap"


class BrowserForms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        cls.browser = playwright.chromium.launch(channel="chrome", chromium_sandbox=True)
        cls.addClassCleanup(cls.browser.close)

    def inspect(self, html, observe=read_view, size="narrow"):
        return capture(self.browser, html, "itinerary", size, None, observe)

    def test_submit_handler_receives_click_and_enter_with_clipped_hint(self):
        # Use the same interaction path as real answers. Invalid input uses
        # pointer submission and the corrected value uses keyboard submission.
        html = (Path(__file__).parent / "fixtures/itinerary.html").read_text(encoding="utf-8")
        form = (html.replace('<section data-testid="editor">', '<section data-testid="editor"><form>')
                .replace('</section>', '</form></section>')
                .replace('<button data-testid="undo"', '<button type="button" data-testid="undo"')
                .replace("save.onclick = () => {", "save.form.onsubmit = e => { e.preventDefault();")
                .replace("滨海步道", f'<i style="{_HINT};clip-path:inset(50%)"><b>一号站点</b></i>滨海步道'))
        self.assertIn("save.form.onsubmit", form)
        wide = self.inspect(form, size="wide")
        notes = []
        checks = self.inspect(form, lambda page: measure(page, "itinerary", wide, notes))
        self.assertEqual(sum(checks.values()), 10, (checks, notes))
        self.assertEqual(notes, [])

    def test_external_form_submission_is_still_blocked_before_a_request(self):
        requests, violations = [], []

        def submit(page):
            page.on("request", lambda request: requests.append(request.url))
            page.evaluate("""() => {
                document.addEventListener('securitypolicyviolation', e => {
                    document.body.dataset.blocked = e.effectiveDirective;
                });
            }""")
            with page.expect_console_message(predicate=lambda event: event.text == "offline-violation"):
                page.locator("button").click(no_wait_after=True)
            violations.append(page.evaluate("document.body.dataset.blocked"))

        html = '<form action="https://outside.invalid/" method="post"><button>确认</button></form>'
        with self.assertRaisesRegex(ValueError, "违反离线页面约束"):
            self.inspect(html, submit)
        self.assertEqual(violations, ["form-action"])
        self.assertFalse(requests)

    def test_clipped_text_can_neither_overflow_nor_supply_required_content(self):
        for clip in ("clip-path:inset(50%)", "clip:rect(0,0,0,0)"):
            with self.subTest(clip=clip):
                view = self.inspect(f"""
                    <button data-testid="stop-1">滨海步道
                        <span style="{_HINT};{clip}"><b data-testid="error">灯塔 3 件</b></span>
                    </button>""")
                self.assertTrue(view["stop-1"].fits)
                self.assertEqual(view["stop-1"].text, "滨海步道")
                self.assertNotIn("error", view.elements)
                self.assertFalse(view.unit)

    def test_visible_truncation_still_fails_even_with_an_assistive_class(self):
        for css in (_HINT, "display:block;width:30px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis"):
            with self.subTest(css=css):
                view = self.inspect(f"""
                    <button data-testid="stop-1">滨海步道
                        <span aria-hidden="true" class="sr-only" style="{css}">真实可见的长标题</span>
                    </button>""")
                self.assertFalse(view["stop-1"].fits)

    def test_type_size_is_measured_on_each_fresh_view(self):
        html = """<style>p { font-size: 1rem } @media(min-width: 800px) { p { font-size: 125% } }</style>
            <p data-testid="detail">正文</p>"""
        self.assertEqual(self.inspect(html)["detail"].font, 16)
        self.assertEqual(self.inspect(html, size="wide")["detail"].font, 20)
