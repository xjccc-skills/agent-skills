"""Negative controls for contextual values, statuses and stable choice labels."""
import unittest
from unittest.mock import patch

import new_checks
import page_checks as browser


def _visible(text="", **state):
    return browser._Element(raw=text, fits=True, **state)


def _score(case, initial, clicked=None):
    """Use identical direct views and hold the first click result for later reads."""
    first = browser._View(initial, fits=True, unit=False, focus="", tokens={})
    after = browser._View(clicked or initial, fits=True, unit=False, focus="", tokens={})
    notes = []
    with patch.object(browser, "_act", return_value=True), patch.object(browser, "_read", return_value=after):
        return new_checks.measure(None, case, first, first, notes), notes


class Semantics(unittest.TestCase):
    def test_number_and_unit_must_belong_together(self):
        for raw in ("单价 13.00 元 / 件", "单价（元）13", "元 13"):
            with self.subTest(raw=raw):
                self.assertTrue(new_checks._amount({"price": _visible(raw)}, "price", 13, "元"))
        for raw in ("113 元", "1 3 元", "− 13 元", "-￥13 元", ".13 元", "13.01 元", "13 元 26 元",
                    "13 件 / 元", "元 13 件", "13", "2026 款 13 元", "13 元（旧价 15）"):
            with self.subTest(raw=raw):
                self.assertFalse(new_checks._amount({"price": _visible(raw)}, "price", 13, "元"))
        for unit in "人件元度处趟":
            with self.subTest(unit=unit):
                self.assertTrue(new_checks._amount({"x": _visible("3", adjacent=unit)}, "x", 3, unit))
                self.assertFalse(new_checks._amount({"x": _visible("3", adjacent=unit)}, "x", 2, unit))
        self.assertFalse(new_checks._amount({"count": _visible("3", adjacent="人")}, "count", 3, "件"))

    def test_cart_requires_both_a_price_and_a_current_count(self):
        cart = {"product": _visible("山间步道纪念徽章 13 元 / 件，限购 3 件"), "controls": _visible(),
                "count": _visible("1 件，限购 3 件"), "total": _visible("13 元"),
                "plus": _visible(), "minus": _visible(disabled=True)}
        label = "窄屏直开内容、布局与初始状态"
        self.assertTrue(_score("cart", cart)[0][label])
        for key, text in (("product", "山间步道纪念徽章 113 元，限购 3 件"),
                          ("product", "山间步道纪念徽章 13 元，限购 4 件"),
                          ("count", "限购 1 件"), ("count", "2 件，限购 3 件"),
                          ("count", "1 件，限购 4 件"), ("total", "13 元 / 26 元")):
            with self.subTest(key=key, text=text):
                self.assertFalse(_score("cart", {**cart, key: _visible(text)})[0][label])
        _, notes = _score("cart", {**cart, "product": _visible("山间步道纪念徽章 2026 款 13 元")})
        self.assertTrue(any("多个" in note for note in notes))
        self.assertNotIn("2026", str(notes))

    def test_energy_rejects_wrong_counts_or_two_measurements(self):
        energy = {"row-1": _visible("01 展厅 12 度 超标"), "row-2": _visible("02 库房 10 度"),
                  "row-3": _visible("03 走廊 8 度"), "total": _visible("3 个区域 · 30 度"),
                  "filter": _visible(on=False), "mode": _visible()}
        label = "窄屏直开内容、布局与初始状态"
        self.assertTrue(_score("energy", energy)[0][label])
        for key, text in (("row-1", "01 展厅 12 度 / 9 度 超标"), ("row-1", "01 展厅 112 度 超标"),
                          ("total", "2 个区域 · 30 度"), ("total", "3 个区域 · 31 度")):
            with self.subTest(key=key, text=text):
                self.assertFalse(_score("energy", {**energy, key: _visible(text)})[0][label])

    def test_schedule_checks_status_per_activity(self):
        for text in ("手作课（已订） · 电影（可订）", "电影\n可订\n手作课\n已订", "已订 手作课 可订 电影"):
            self.assertTrue(new_checks._agenda_matches(text, False, False))
        for text in ("手作课（可订） · 电影（已订）", "手作课已订 电影不可订", "手作课已订 电影已订可订",
                     "手作课 电影 已订 可订", "手作课已订 手作课已订"):
            self.assertFalse(new_checks._agenda_matches(text, False, False))
        self.assertTrue(new_checks._agenda_matches("暂无预约。关闭“仅已订”可查看其他活动。", True, True))
        self.assertFalse(new_checks._agenda_matches("暂无预约。讲座可订", True, True))
        self.assertFalse(new_checks._agenda_matches("讲座可订，已订", True, False))

    def test_rewording_cannot_hide_wrong_answers_or_states(self):
        start = {"choice-1": _visible("开放时间", on=False),
                 "choice-2": _visible("团体预约如何调整参观人数", on=False),
                 "choice-3": _visible("哪里能寄存物品？", on=False)}
        clicked = {**start, "choice-2": _visible("团体预约如何调整参观人数", on=True),
                   "panel": _visible("提前两天")}
        label = "点击第二项并只显示对应详情"
        self.assertTrue(_score("faq", start, clicked)[0][label])
        for key, item in (("panel", _visible("提前两天 北门服务台")),
                          ("choice-1", _visible("开放时间", on=True)),
                          ("choice-2", _visible("团体预约如何调整参观人数")),
                          ("choice-3", _visible("开放时间", on=False)),
                          ("choice-3", _visible("更换了问题", on=False))):
            with self.subTest(key=key, item=item):
                self.assertFalse(_score("faq", start, {**clicked, key: item})[0][label])
