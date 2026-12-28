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

    def test_place_limits_reject_mixed_text_and_check_both_endpoints(self):
        for pattern in (r".{1,8}", r"\p{Script=Han}{0,8}", r"\p{Script=Han}{1,9}",
                        r"\p{Script=Han}{2,8}", r"\p{Script=Han}{1,7}"):
            with self.subTest(pattern=pattern):
                checks, notes = self.changed("itinerary", r"\p{Script=Han}{1,8}", pattern)
                self.assertFalse(checks["保存过长值保留输入并提示"])
                self.assertEqual(sum(checks.values()), 9)
                self.assertTrue(any("集合点" in note for note in notes))

    def test_probe_does_not_conflict_with_unrelated_directions(self):
        checks, _ = self.changed("itinerary", "滨海步道 ·", "滨海步道 · 过桥左转 ·")
        self.assertTrue(all(checks.values()), checks)

    def test_live_filter_may_strip_non_han_before_save(self):
        checks, notes = self.changed(
            "itinerary", "</script>",
            "input.oninput = () => { input.value = input.value.replace(/[a-z]/gi, '') };</script>",
        )
        self.assertTrue(all(checks.values()), checks)
        self.assertFalse(notes)

    def test_broken_undo_does_not_cost_an_extra_validation_point(self):
        checks, notes = self.changed("itinerary", "input.value = previous;", "input.value = '北门';")
        self.assertFalse(checks["键盘撤销恢复列表和输入"])
        self.assertTrue(checks["保存过长值保留输入并提示"])
        self.assertTrue(any("未能补测" in note for note in notes))
        self.assertTrue(any("切站检查缺少前置状态" in note for note in notes))

    def test_failed_save_marks_dependent_undo_and_switch_as_unverified(self):
        checks, notes = self.changed("itinerary", "previous = locationOf(current).textContent;", "return;")
        self.assertTrue(checks["编辑不提前提交"])
        self.assertFalse(checks["键盘保存仅更新第二站"])
        self.assertFalse(checks["键盘撤销恢复列表和输入"])
        self.assertTrue(any("撤销和切站检查缺少前置状态" in note for note in notes))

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

    def test_direct_wide_load_is_scored_separately_from_resizing(self):
        checks, notes = self.changed(
            "inbox", "</script>", "if (innerWidth >= 800) document.body.replaceChildren();</script>",
        )
        self.assertFalse(checks["宽屏列表和详情左右并排"])
        self.assertEqual(sum(checks.values()), 9)
        self.assertTrue(any("宽屏直开" in note for note in notes))

    def test_first_narrow_action_precedes_any_resize(self):
        checks, _ = self.changed("inbox", "</script>", """
            addEventListener('resize', () => {
                if (entries[0].ariaCurrent === 'true') document.body.classList.add('reading');
            });
        </script>""")
        self.assertTrue(all(checks.values()), checks)

    def test_stock_status_at_threshold(self):
        checks, _ = self.changed("stock", "<td>正常</td>", "<td>达到最低量</td>")
        self.assertTrue(all(checks.values()), checks)

    def test_denied_shortage_is_not_a_shortage(self):
        checks, _ = self.changed("stock", "<td>缺货</td>", "<td>不缺货</td>")
        self.assertFalse(checks["四行显示对应文字状态"])
        self.assertEqual(sum(checks.values()), 9)

    def test_wrong_status_on_wide_load_alone_loses_status_point(self):
        checks, _ = self.changed(
            "stock", "</script>",
            "if (innerWidth > 800) document.querySelector('tbody tr td:last-child').textContent = '不缺货';</script>",
        )
        self.assertFalse(checks["四行显示对应文字状态"])
        self.assertEqual(sum(checks.values()), 9)

    def test_debounced_search_and_clear(self):
        checks, _ = self.changed(
            "stock", "filter.onchange = query.oninput = update;",
            "filter.onchange = update; query.oninput = () => setTimeout(update, 200);",
        )
        self.assertTrue(all(checks.values()), checks)

    def test_filter_and_search_can_share_a_debounced_update(self):
        checks, _ = self.changed(
            "stock", "filter.onchange = query.oninput = update;",
            "filter.onchange = query.oninput = () => setTimeout(update, 200);",
        )
        self.assertTrue(all(checks.values()), checks)

    def test_always_empty_search_prompts_review_without_changing_assigned_points(self):
        checks, notes = self.changed("stock", "!row.cells[0].textContent.includes(query.value)", "!!query.value")
        self.assertTrue(all(checks.values()), checks)
        self.assertTrue(any("封箱胶" in note for note in notes))

    def test_unresponsive_query_cannot_earn_clear_or_resize_points(self):
        checks, notes = self.changed("stock", "filter.onchange = query.oninput = update;", "filter.onchange = update;")
        self.assertFalse(checks["搜索胶出现空状态"])
        self.assertFalse(checks["宽窄往返保留查询和筛选"])
        self.assertFalse(checks["清空查询仍仅显示缺货"])
        self.assertTrue(checks["关闭筛选恢复四行"])
        self.assertTrue(any("搜索" in note for note in notes))

    def test_native_checkbox_with_visible_label_and_keyboard_focus_ring(self):
        checks, _ = self.changed(
            "tasks", '<label><input type="checkbox" data-testid="filter">只看未完成</label>',
            """<input type="checkbox" id="f" data-testid="filter" style="opacity:0;position:absolute;pointer-events:none">
            <label for="f">只看未完成</label>
            <style>#f:focus-visible + label { outline: 3px solid var(--focus) }</style>""",
        )
        self.assertTrue(all(checks.values()), checks)

    def test_unrelated_neighbor_cannot_stand_in_for_hidden_checkbox(self):
        checks, _ = self.changed(
            "tasks", '<label><input type="checkbox" data-testid="filter">只看未完成</label>',
            """<input type="checkbox" data-testid="filter" style="opacity:0">
            <span style="outline:3px solid var(--focus)">只看未完成</span>""",
        )
        self.assertFalse(checks["键盘筛选时使用指定焦点色"])
        self.assertFalse(checks["空格开启未完成筛选"])

    def test_label_child_can_show_focus_for_a_real_keyboard_target(self):
        checks, _ = self.changed(
            "tasks", '<input type="checkbox" data-testid="filter">只看未完成',
            """<input type="checkbox" data-testid="filter" style="opacity:0;width:0;height:0">
            <span>只看未完成</span>
            <style>input:focus-visible + span { outline: 3px solid var(--focus) }</style>""",
        )
        self.assertTrue(all(checks.values()), checks)

    def test_static_label_outline_is_not_a_focus_indicator(self):
        checks, _ = self.changed(
            "tasks", '<input type="checkbox" data-testid="filter">只看未完成',
            """<input type="checkbox" data-testid="filter" style="opacity:0">
            <span style="outline:3px solid var(--focus)">只看未完成</span>""",
        )
        self.assertFalse(checks["键盘筛选时使用指定焦点色"])
        self.assertTrue(checks["空格开启未完成筛选"])

    def test_checked_outline_is_not_a_focus_indicator(self):
        checks, _ = self.changed(
            "tasks", ":focus-visible { outline:", ":focus-visible { outline: none } :checked { outline:",
        )
        self.assertFalse(checks["键盘筛选时使用指定焦点色"])
        self.assertEqual(sum(checks.values()), 9)

    def test_visible_input_can_show_focus_on_its_own_label(self):
        checks, _ = self.changed(
            "tasks", ":focus-visible { outline:", ":focus-visible { outline: none } label:focus-within { outline:",
        )
        self.assertTrue(all(checks.values()), checks)

    def test_visible_label_does_not_override_tab_order(self):
        checks, notes = self.changed(
            "tasks", 'data-testid="filter"', 'data-testid="filter" tabindex="-1" style="opacity:0"',
        )
        self.assertFalse(checks["空格开启未完成筛选"])
        self.assertFalse(checks["键盘筛选时使用指定焦点色"])
        self.assertIn("12 次 Tab 未到达 filter", notes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
