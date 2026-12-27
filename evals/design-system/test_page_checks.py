"""Scoring regressions that also run without Playwright or a browser."""
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import page_checks as checks


def view(elements):
    return checks._View(elements, fits=True, unit=True, focus="", tokens={})


class PageChecks(unittest.TestCase):
    def test_contract_matches_cases_and_fixtures(self):
        root = Path(__file__).parent
        self.assertEqual(set(checks.VIEWPORTS), {p.stem for p in (root / "cases").glob("*.md")})
        for case, sizes in checks.VIEWPORTS.items():
            with self.subTest(case=case):
                task = (root / "cases" / f"{case}.md").read_text(encoding="utf-8")
                self.assertLess(sizes[0][0], sizes[1][0])
                for width, height in sizes:
                    self.assertIn(f"{width}×{height}", task)
                self.assertIn("data-testid", checks.instructions(case))
                self.assertTrue((root / "fixtures" / f"{case}.html").is_file())

    @patch.object(checks, "_act", return_value=False)
    @patch.object(checks, "_read", return_value=view({}))
    def test_missing_controls_fail_ten_checks_without_aborting(self, read, act):
        page = Mock()
        page.evaluate.return_value = False
        for case in checks.VIEWPORTS:
            with self.subTest(case=case):
                metrics = checks.measure(page, case)
                self.assertEqual(len(metrics), 10)
                self.assertTrue(all(value is False for value in metrics.values()))

    def test_static_detail_cannot_claim_message_switch(self):
        unchanged = view({
            "message-1": checks._Element("改签提醒", fits=True, on=True),
            "detail": checks._Element("车次 G12", fits=True),
        })
        with patch.object(checks, "_read", return_value=unchanged), patch.object(checks, "_act", return_value=True):
            metrics = checks.measure(Mock(), "inbox")
        self.assertIs(metrics["点击第一条显示车次"], False)

    def test_stock_values_cannot_move_between_rows(self):
        rows = {
            f"item-{i}": checks._Element(f"{name}\t" + "\t".join(numbers), fits=True)
            for i, (name, numbers) in enumerate(checks._ITEMS, 1)
        }
        rows["item-4"] = checks._Element("标签纸 1,020 120 0", fits=True)
        self.assertTrue(checks._inventory(view(rows)))
        rows["item-1"] = checks._Element("米色防水牛皮纸包装袋（加厚特大号） 8 12 3", fits=True)
        rows["item-3"] = checks._Element("棉绳 0 3 4", fits=True)
        self.assertFalse(checks._inventory(view(rows)))

    def test_clipping_and_missing_state_do_not_pass(self):
        album = view({f"page-{i}": checks._Element(title, fits=True, on=False)
                      for i, title in enumerate(checks._ALBUM, 1)})
        self.assertTrue(checks._list(album, "page", checks._ALBUM))
        self.assertTrue(checks._selected(album))
        album.elements["page-4"] = checks._Element("归途", fits=False)
        self.assertFalse(checks._list(album, "page", checks._ALBUM))
        self.assertFalse(checks._selected(album))

    def test_color_requires_declaration_and_rendered_color(self):
        inbox = view({"message-2": checks._Element(colors="rgb(48, 75, 137)")})
        self.assertFalse(inbox.color("action", "304b89", "message-2"))
        inbox.tokens["action"] = "#304b89"
        self.assertTrue(inbox.color("action", "304b89", "message-2"))
        self.assertFalse(inbox.color("action", "304b89", "message-3"))
