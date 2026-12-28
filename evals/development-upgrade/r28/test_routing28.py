"""Exercise role and page invariants independently of the 144 expected menus."""
from collections import Counter
from itertools import permutations
from unittest import TestCase
from unittest.mock import patch

import routing28 as r
import materials27
import routing27
from paper import SKILLS

DELIVERY, REVIEW, _ = SKILLS


class Routing(TestCase):
    def test_sources_and_expected_menus(self):
        self.assertEqual(r.SCENES[:72], routing27.SCENES)
        self.assertEqual(list(r.PROBES), [f"read{i}" for i in range(1, 145)])
        self.assertEqual(len({t for t, _ in r.SCENES}), 144)
        self.assertEqual(Counter(len(p) for _, p in r.SCENES), {0: 60, 1: 45, 2: 39})
        for text, target in r.SCENES:
            with self.subTest(text=text):
                pages, optional = r.route(text)
                self.assertEqual(pages, target)
                self.assertFalse(set(pages).intersection(optional))
                self.assertLessEqual(len(optional), 2)
                if not target:
                    self.assertFalse(optional)

    def test_prior_task_entry_and_page_coverage(self):
        for task in materials27.SUITES["all"]:
            text = materials27.question(task)
            with self.subTest(task=task):
                choice = r.select(text)
                old = routing27.select(text)
                self.assertEqual((choice.level, choice.entries), (old.level, old.entries))
                self.assertEqual(set(choice.pages), set(materials27.expected(task)))

    def test_mechanical_edits_never_hide_explicit_work(self):
        low = "只纠正日志中的错字"
        for work in ("修复异步队列重复通知", "检查撤销权限的逻辑", "审查变更", "修正本地表达式",
                     "组建团队验证中间契约", "检查本地函数", "新增一个默认值", "改写配置加载函数"):
            expected = r.select(work)
            for pair in permutations([work, low]):
                for join in ("；随后", "，同时", "。", "\n", "顺便帮我", "也要"):
                    text = join.join(pair)
                    with self.subTest(text=text):
                        self.assertEqual(r.select(text), expected)

    def test_active_targets_in_headings_history_and_quotes(self):
        for text in ("修复“异步队列重复通知”问题。", "只纠正错字。\n## 第二项\n修复异步队列重复通知",
                     "只纠正错字；随后修复权限校验失效的问题。", "只纠正错字\n## 修复队列中的重复项",
                     "只改标题\n## 旧代码重复通知\n修复异步回执", "修复`异步队列`的问题",
                     "修复用户无权读取数据的错误"):
            with self.subTest(text=text):
                self.assertEqual(r.select(text), r.Selection("L2", (DELIVERY, REVIEW), ("state",), ()))
        self.assertEqual(r.select("只改标题，背景是用户无权读取数据。").level, "L0")
        change = r.select("修复队列此前重复通知，并审查回归。")
        self.assertEqual(change, r.Selection("L2", (DELIVERY, REVIEW), ("state", "regression"), ()))
        audit = r.select("只审查本次迁移改动，不修改代码")
        self.assertEqual(audit, r.Selection("L2", (REVIEW,), ("recovery", "regression"), ()))

    def test_direct_team_requests_and_non_requests(self):
        for text in ("使用 development-team 检查金额计算", "使用团队并行修改两个独立模块",
                     "请调用 `development-team` 复验", "请组建团队并行实现本地功能", "用团队完成这次修改"):
            with self.subTest(text=text):
                choice = r.select(text)
                self.assertEqual((choice.level, choice.entries), ("L3", SKILLS))
        for text in ("仅翻译“使用 development-team 检查金额”", "只处理标题，不要使用团队",
                     "修复跨组件接口，要求单人完成", "不要用团队完成这次修改", "只修改标题\n```\n组建团队\n```"):
            with self.subTest(text=text):
                self.assertNotEqual(r.select(text).level, "L3")

    def test_solo_limits_delegation_without_erasing_the_requested_work(self):
        for limit in ("不得使用团队", "禁止使用子代理", "请单人", "不要用团队",
                      "不要使用 development-team ", "无需并行", "不需要分工"):
            for work in ("修复金额计算", "修复异步队列", "修复跨组件协议"):
                with self.subTest(limit=limit, work=work):
                    choice = r.select(limit + work)
                    self.assertEqual(choice.entries, (DELIVERY, REVIEW))
                    self.assertEqual(choice.pages, r.select(work).pages)
        self.assertEqual(r.select("示例是禁止使用团队。现在请团队协作修复跨组件协议").level, "L3")
        self.assertEqual(r.select("禁止使用团队，修复跨组件协议").level, "L2")
        self.assertEqual(r.select("不要用团队，不要修复异步队列，只审查变更"), r.select("只审查变更"))

    def test_negated_delegation_stays_excluded_in_review_only_requests(self):
        for limit in ("不要并行修改代码", "禁止使用子代理修复金额计算", "不需要修复金额计算"):
            for parts in permutations(["只审查变更", limit]):
                with self.subTest(parts=parts):
                    self.assertEqual(r.select("，".join(parts)), r.select("只审查变更"))
        self.assertEqual(r.select("无需修改代码只审查变更"), r.select("只审查变更"))

    def test_review_targets_and_explicit_actions(self):
        for text in ("不修改代码只审查变更", "不做修改只审查变更", "不可修改代码，只审查变更",
                     "不得修复金额计算，只审查变更", "不得修改代码，仅审查变更", "只审查并发修改逻辑，禁止写入",
                     "审查修复建议和修改记录", "只审查代码的修复方案",
                     "只审查跨组件协议和数据库迁移改动，不要修改代码",
                     "只审查前端和后端的修复改动，不要修改代码",
                     "只审查迁移改动和修复变更", "只审查重试和并发修改逻辑，禁止写入"):
            with self.subTest(text=text):
                self.assertEqual(r.select(text).entries, (REVIEW,))
        for text in ("请审查并修复改动中引入的错误", "审查后一起修补", "审查并发逻辑并修复错误",
                     "审查后直接修复错误", "审查并立即修复错误", "请审查并自动修复错误",
                     "审查后按需修复金额计算", "审查后请自行修复", "审查并尽快修复"):
            with self.subTest(text=text):
                self.assertEqual(r.select(text).entries, (DELIVERY, REVIEW))

    def test_solo_review_without_separator_and_qualified_repairs(self):
        for limit in ("禁止使用子代理", "不允许使用子代理", "不要用团队", "不可并行"):
            for target in ("异步队列", "跨组件协议"):
                self.assertEqual(r.select(limit + "只审查" + target), r.select("只审查" + target))
                self.assertEqual(r.select(limit + "，修复" + target).level, "L2")
                self.assertEqual(r.select("只审查变更" + limit + "修复" + target), r.select("只审查变更"))
        for action in ("并自动", "后按需", "后自行", "并尽快"):
            self.assertEqual(r.select("审查" + action + "修复变更中的错误").entries, (DELIVERY, REVIEW))

    def test_review_targets_do_not_delegate_or_hide_work(self):
        for target in ("团队协作方案", "并行修改逻辑", "团队协作代码和修改记录", "，团队协作方案是否合适"):
            self.assertEqual(r.select("只审查" + target).entries, (REVIEW,))
        for text in ("请团队协作只审查变更", "只审查修复方案，请使用团队协作",
                     "请审查本次变更并调用 development-team 复核", "审查本次变更并使用团队验证跨组件协议"):
            self.assertEqual(r.select(text).entries, SKILLS)
        for limit in ("禁止启动子代理请", "禁止使用子代理并", "不允许修改代码"):
            self.assertEqual(r.select(limit + "只审查异步队列"), r.select("只审查异步队列"))
        self.assertEqual(r.select("禁止启动子代理，修复跨组件协议").level, "L2")

    def test_change_and_review_are_independent_of_order(self):
        for work in permutations(["审查变更", "修复金额计算", "修正异步队列回执", "只翻译提示文字"]):
            choice = r.select("，".join(work))
            self.assertEqual(choice.entries, (DELIVERY, REVIEW))
            self.assertEqual(choice.pages, ("limits", "state", "regression"))
        for text in ("修复后审查", "审查并修复", "审查变更及修复", "修正后再审查此次改动", "审查后一起修补"):
            with self.subTest(text=text):
                self.assertEqual(r.select(text).entries, (DELIVERY, REVIEW))

    def test_review_only_including_negated_and_quoted_fixes(self):
        for text in ("只审查此次改动", "审查修复后的变更", "不实施修复，只审查变更", "只审查变更，修复工作稍后再做",
                     "审查缓存变更，不用修复金额计算", "审查变更。背景是修改权限", "审查变更，例句为“先修复，再改进”",
                     "只审查变更，给出修复建议", "审查变更，不进行修复", "审查变更，示例：先实现并发读取"):
            with self.subTest(text=text):
                self.assertEqual(r.select(text), r.Selection("L2", (REVIEW,), ("regression",), ()))

    def test_examples_and_exclusions_do_not_suppress_live_clauses(self):
        self.assertEqual(r.select("不做界面调整同时修复异步队列").pages, ("state",))
        for prefix in ("暂不审查重构", "只翻译“检查异步回执，修正余额”", "背景是队列重试", "不处理数据库迁移",
                       "只处理标点\n```\n检查金额和并发\n```", "仅校对迁移说明的错别字", "只翻译重试提示"):
            body = "分工协作核对中间契约"
            with self.subTest(prefix=prefix):
                self.assertEqual(r.select(prefix + "；" + body), r.Selection("L3", SKILLS, ("handoff",), ()))

    def test_roles_and_topics_are_derived_from_prose(self):
        with patch.dict(r.PROBES, clear=True):
            self.assertEqual(r.select("只改帮助页标题").level, "L0")
            self.assertEqual(r.select("修复单个本地显示函数"), r.Selection("L1", (DELIVERY,), (), ()))
            self.assertEqual(r.select("修复异步翻译队列").pages, ("state",))
            self.assertEqual(r.select("只读核对金额计算").pages, ("limits",))
            self.assertEqual(r.select("核对放行证据").entries, (DELIVERY,))
            self.assertEqual(r.select("请求团队协作，只翻译提示文字").level, "L3")
            self.assertEqual(r.select("分别验收两个模块的互操作结果").entries, SKILLS)
            self.assertEqual(r.select("不用团队，修复跨组件接口").entries, (DELIVERY, REVIEW))
            self.assertEqual(r.select("只纠正金额计算").pages, ("limits",))
            self.assertEqual(r.select("只做审查，不实施修复").entries, (REVIEW,))
            self.assertFalse(r.select("取值在 2 到 5 之间（含端点）").optional)
            self.assertIn("handoff", r.select("请核对服务端点").optional)
