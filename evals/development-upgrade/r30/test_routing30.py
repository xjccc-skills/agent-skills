"""R29 audit reproductions and independent role/menu assertions, no inference."""
from contextlib import redirect_stdout
from io import StringIO
from itertools import permutations
from unittest import TestCase
from unittest.mock import patch

import routing30 as r
import materials28
from paper import SKILLS
from route_cases30 import BOTH, HOLDOUT, REVIEW, scenes
from routing28 import Selection


class Routing(TestCase):
    def test_collaboration_is_an_action_not_a_review_target(self):
        for req in ("请审查本次变更并且使用团队验证", "请审查本次变更并让团队协作验证",
                    "请审查本次变更并调用子代理", "请调用子代理审查本次变更", "使用团队审查本次变更"):
            with self.subTest(req=req):
                self.assertEqual(r.select(req), Selection("L3", SKILLS, ("regression",), ()))
        self.assertEqual(r.select("只审查团队协作方案"), Selection("L2", (REVIEW,), ("regression",), ()))
        self.assertEqual(r.select("请使用子代理修复本地函数"), Selection("L3", SKILLS, (), ()))

    def test_solo_restrictions_dominate_parallel_triggers_but_keep_topics(self):
        for restriction in ("禁止委派子代理", "请单人独立完成", "不允许使用团队", "请勿并行", "无需委派"):
            for parts in permutations([restriction, "修复跨组件协议"]):
                with self.subTest(parts=parts):
                    self.assertEqual(r.select("，".join(parts)), Selection("L2", BOTH, ("handoff",), ()))
        self.assertEqual(r.select("请单人独立完成修复跨组件协议"), Selection("L2", BOTH, ("handoff",), ()))

    def test_exclusions_are_local_to_the_action(self):
        review = Selection("L2", (REVIEW,), ("state", "regression"), ())
        for limit in ("不改代码", "不修改代码", "请勿修改代码", "不允许修改代码"):
            for link in ("只", "请", "，", "，仅", "请只"):
                with self.subTest(limit=limit, link=link):
                    self.assertEqual(r.select(limit + link + "审查异步队列"), review)
        for a, b in permutations(["只审查变更", "请不要用团队修复异步队列"]):
            for link in ("。", "，", "\n", ""):
                text = "第一项" + a + link + "第二项" + b
                self.assertEqual(r.select(text), Selection("L2", BOTH, ("state", "regression"), ()))
        self.assertEqual(r.select("不要修复金额计算，只审查异步队列"), review)
        self.assertEqual(r.select("只审查异步队列，禁止使用子代理修复金额计算"), review)

    def test_distinguish_nouns_from_repairs_with_modifiers(self):
        audit = Selection("L2", (REVIEW,), ("regression", "handoff"), ())
        for link in ("和", "的", "及"):
            self.assertEqual(r.select("只审查跨组件协议" + link + "实现细节，不修改代码"), audit)
        self.assertEqual(r.select("审查修复变更"), Selection("L2", (REVIEW,), ("regression",), ()))
        for verb in ("后按要求修复变更中的错误", "后按本次说明修复变更", "并实现功能", "并且按要求修复"):
            self.assertEqual(r.select("审查" + verb), Selection("L2", BOTH, ("regression",), ()))

    def test_quote_objects_and_background_boundaries(self):
        for req in ("仅将标题修改为‘修复跨组件协议’，不要修改代码", "将文案改为“修复跨组件协议”",
                    "只改标题。背景是昨天出错，异步队列仍在重试。", "只改标题。示例：单人处理，修复跨组件协议。"):
            self.assertEqual(r.select(req), Selection("L0", (), (), ()))
        self.assertEqual(r.select("修复‘跨组件协议’"), Selection("L3", SKILLS, ("handoff",), ()))
        self.assertEqual(r.select("只校对错字。\n## 契约\n修复跨组件协议"), r.select("修复跨组件协议"))
        self.assertEqual(r.select("背景是昨天出错，异步队列仍在重试。现在修复金额计算"), r.select("修复金额计算"))

    def test_paper_appendices_preserve_the_138_historical_selections(self):
        for task in materials28.SUITES["all"]:
            with self.subTest(task=task):
                text = materials28.question(task)
                self.assertEqual(r.select(text), r.lex.select(text))
                self.assertEqual(set(r.select(text).pages), set(materials28.expected(task)))

    def test_disjoint_cases_and_full_contracts(self):
        original = list(scenes())
        self.assertEqual((len(original), len(HOLDOUT)), (144, 16))
        self.assertEqual(len({req for req, _ in original + list(HOLDOUT)}), 160)
        with patch.dict(r.PROBES, clear=True):
            for req, expected in original + list(HOLDOUT):
                with self.subTest(req=req):
                    self.assertEqual(r.select(req), expected)
        with redirect_stdout(StringIO()):
            self.assertEqual(r.routes(), 0)
            # A wrong entry must fail even if every topic stays correct.
            with patch.object(r, "select", side_effect=r.lex.select):
                self.assertEqual(r.routes(), 1)

    def test_distractors_retain_controls_and_skip_opportunities(self):
        catalog = {key: "body-" + key for key in r.MENU}
        reverse = dict(reversed(list(catalog.items())))
        positions = set()
        for task, (_, target) in r.PROBES.items():
            with self.subTest(task=task):
                menu = r.distractors(task, catalog, "a")
                self.assertEqual(len(menu), 4)
                self.assertTrue(set(target) < menu.keys())
                self.assertTrue(menu.items() <= catalog.items())
                self.assertEqual(list(menu), list(r.distractors(task, reverse, "a")))
                positions.update(list(menu).index(k) for k in target)
        self.assertEqual(positions, set(range(4)))
        self.assertNotEqual(list(r.distractors("read1", catalog, "a")), list(r.distractors("read1", catalog, "b")))
        del catalog["recovery"]
        with self.assertRaises(ValueError):
            r.distractors("read1", catalog, "a")
