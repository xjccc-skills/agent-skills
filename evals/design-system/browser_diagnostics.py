"""Chrome regressions for broken controls and their downstream diagnostics."""
from pathlib import Path
import unittest

from render_page import render


class BrowserDiagnostics(unittest.TestCase):
    def changed(self, case, source, replacement):
        html = (Path(__file__).parent / "fixtures" / f"{case}.html").read_text(encoding="utf-8")
        self.assertIn(source, html)
        result = render("chrome", case, html.replace(source, replacement, 1))
        self.assertEqual(len(result["checks"]), 10)
        self.assertLessEqual(len(result["diagnostics"]), 8)
        return result["checks"], result["diagnostics"]

    def test_ambiguous_back_and_missing_detail_are_reported_without_leaking_dom_text(self):
        checks, notes = self.changed(
            "inbox", '<p data-testid="detail">',
            '<button hidden data-testid="back">私人备注</button><p data-testid="private-detail">',
        )
        self.assertIn("标记重复 back", notes)
        self.assertIn("缺少标记 detail", notes)
        self.assertNotRegex(str(notes), "私人备注|private-detail")
        self.assertFalse(checks["回车返回列表保留当前项"])

    def test_showing_both_values_is_not_a_save(self):
        checks, _ = self.changed(
            "itinerary", "<span>西门</span>", "<span>西门</span> 北门",
        )
        self.assertFalse(checks["编辑不提前提交"])
        self.assertFalse(checks["键盘保存仅更新第二站"])
        self.assertFalse(checks["键盘撤销恢复列表和输入"])

    def test_broken_space_does_not_turn_into_a_pointer_retry(self):
        checks, notes = self.changed(
            "tasks", "filter.onchange = refresh;",
            "filter.onkeydown = e => { if (e.code === 'Space') e.preventDefault() }; filter.onchange = refresh;",
        )
        self.assertFalse(checks["空格开启未完成筛选"])
        self.assertFalse(checks["首项消失后焦点仍可操作"])
        self.assertTrue(any("筛选从关闭变为开启" in note for note in notes))

    def test_losing_focus_and_reaching_undo_by_tab_are_distinct_events(self):
        checks, notes = self.changed("tasks", "undo.focus()", "task.blur()")
        self.assertFalse(checks["首项消失后焦点仍可操作"])
        self.assertTrue(checks["出现可操作的撤销"])
        self.assertTrue(checks["撤销后原位恢复未完成项"])
        self.assertTrue(any("焦点" in note for note in notes))


if __name__ == "__main__":
    unittest.main(verbosity=2)
