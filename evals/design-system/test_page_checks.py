"""Scoring regressions that also run without Playwright or a browser."""
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import field_cases
import new_cases
import page_checks as checks


def view(elements):
    return checks._View(elements, fits=True, unit=True, focus="", tokens={})


class PageChecks(unittest.TestCase):
    def test_contract_matches_cases_and_fixtures(self):
        root = Path(__file__).parent
        original = {p.stem for p in (root / "cases").glob("*.md")}
        self.assertEqual(set(checks.VIEWPORTS), original | set(new_cases.TITLES) | set(field_cases.TITLES))
        self.assertEqual(checks.VIEWPORTS.keys(), checks._INITIAL.keys())
        self.assertEqual(checks.VIEWPORTS.keys(), checks._MARKERS.keys())
        for case, sizes in checks.VIEWPORTS.items():
            with self.subTest(case=case):
                if case in original:
                    task = (root / "cases" / f"{case}.md").read_text(encoding="utf-8")
                    self.assertTrue((root / "fixtures" / f"{case}.html").is_file())
                else:
                    task = (field_cases if case in field_cases.TITLES else new_cases).task(case)
                self.assertLess(sizes[0][0], sizes[1][0])
                for width, height in sizes:
                    self.assertIn(f"{width}×{height}", task)
                self.assertIn("data-testid", checks.instructions(case))

    @patch.object(checks, "_act", return_value=False)
    @patch.object(checks, "_read", return_value=view({}))
    def test_missing_controls_fail_ten_checks_without_aborting(self, read, act):
        page = Mock()
        page.evaluate.return_value = False
        for case in checks.VIEWPORTS.keys() - new_cases.VIEWPORTS.keys():
            with self.subTest(case=case):
                metrics = checks.measure(page, case, view({}))
                self.assertEqual(len(metrics), 10)
                self.assertTrue(all(value is False for value in metrics.values()))

    def test_static_detail_cannot_claim_message_switch(self):
        unchanged = view({
            "message-1": checks._Element("改签提醒", fits=True, on=True),
            "detail": checks._Element("车次 G12", fits=True),
        })
        with patch.object(checks, "_read", return_value=unchanged), patch.object(checks, "_act", return_value=True):
            metrics = checks.measure(Mock(), "inbox", unchanged)
        self.assertIs(metrics["点击第一条显示车次"], False)

    def test_static_third_message_does_not_prove_resize_retained_selection(self):
        static = view({
            "message-3": checks._Element("住宿确认", fits=True, on=True),
            "detail": checks._Element("房号 302", fits=True),
        })
        static.counts = {"message-1": 2, "message-3": 1, "private-marker": 1}
        notes = []
        with patch.object(checks, "_read", return_value=static), patch.object(checks, "_act", return_value=True):
            metrics = checks.measure(Mock(), "inbox", static, notes)
        self.assertFalse(metrics["缩窄保留第三条"] or metrics["再次展开仍显示第三条"])
        self.assertIn("标记重复 message-1", notes)
        self.assertIn("缺少标记 message-2", notes)
        self.assertNotIn("private-marker", " ".join(notes))
        self.assertTrue(any("无法证实" in note for note in notes))

    def test_first_task_must_have_been_present_to_award_focus_and_undo(self):
        static = view({
            "task-2": checks._Element("邮寄资料", fits=True),
            "filter": checks._Element(on=True),
            "undo": checks._Element("撤销", fits=True),
        })
        static.focus = "undo"
        static.counts = dict.fromkeys(static.elements, 1)
        notes = []
        with patch.object(checks, "_read", return_value=static), patch.object(checks, "_act", return_value=True):
            metrics = checks.measure(Mock(), "tasks", static, notes)
        for label in ("键盘完成后只剩第二项", "首项消失后焦点仍可操作", "出现可操作的撤销"):
            self.assertFalse(metrics[label])
        self.assertTrue(any("缺少前置状态" in note for note in notes))

    def test_task_controls_must_belong_to_corresponding_rows(self):
        tasks = view({"task-list": checks._Element()})
        for index, (title, due) in enumerate(checks._TASKS, 1):
            row = f"task-{index}"
            tasks.elements[row] = checks._Element(title + due, fits=True)
            tasks.elements[f"done-{index}"] = checks._Element(task=row, fits=True)
        self.assertTrue(checks._tasks_fit(tasks))
        tasks.elements["done-1"] = checks._Element(task="task-2", fits=True)
        self.assertFalse(checks._tasks_fit(tasks))

    def test_notes_are_unique_bounded_and_do_not_copy_page_content(self):
        page = view({"query": checks._Element("private", value="secret")})
        page.counts = {"query": 1, "filter": 1}
        notes = []
        markers = checks._INITIAL["stock"]
        checks._markers(page, markers, notes)
        checks._markers(page, markers, notes)
        self.assertIn("当前步骤不可见 filter", notes)
        self.assertEqual(len(notes), 5)
        self.assertNotRegex(str(notes), "private|secret")
        checks._markers(page, checks._INITIAL["tasks"], notes)
        self.assertEqual(len(set(notes)), 8)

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

    def test_stock_status_resolves_negation_before_matching(self):
        for text in ("达最低量", "达到最低量", "库存正常", "不缺货", "不是缺货", "无短缺", "无需补货"):
            with self.subTest(text=text):
                self.assertTrue(checks._status_matches(text, False))
                self.assertFalse(checks._status_matches(text, True))
        for text in ("缺货", "未达标", "不达标", "未达到最低量", "库存不足", "待补足"):
            with self.subTest(text=text):
                self.assertTrue(checks._status_matches(text, True))
                self.assertFalse(checks._status_matches(text, False))
        for text in ("", "最低量", "缺货且充足", "不缺货/缺货"):
            self.assertFalse(checks._status_matches(text, True) or checks._status_matches(text, False))

    def test_wait_stops_at_condition_or_deadline(self):
        before, after = view({}), view({"empty": checks._Element()})
        with patch.object(checks, "read_view", side_effect=[before, after]) as read:
            self.assertIs(checks._read(Mock(), wait_for=lambda v: "empty" in v.elements), after)
            self.assertEqual(read.call_count, 2)
        with patch.object(checks, "read_view", return_value=before) as read, \
                patch.object(checks, "monotonic", side_effect=[0, 0.2, 0.85]):
            self.assertIs(checks._read(Mock(), wait_for=lambda v: False), before)
            self.assertEqual(read.call_count, 2)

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
