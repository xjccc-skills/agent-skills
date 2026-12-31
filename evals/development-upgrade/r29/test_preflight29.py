"""Drive diagnostics through the production paper, feedback and grading logic."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import preflight29 as p
from materials28 import IMPACT, SUITES, expected
from materials29 import build
from paper import decode, encode
from records23 import unknown
from test_runner28 import answer, config, from_csv
from trials28 import trial


def check(overrides=None, models=None):
    plan, book, papers = build(dict(config(tasks=p.CHECK_TASKS), mode="fixed", reader="local",
                                    models=models or ["m1"], stage="check", guarded=False, quick=False))

    def ask(row, phase, paper):
        default = unknown("ok", answer(row["task"]))
        return (overrides or {}).get((row["task"], phase), default), []

    rows = [trial(book, r, papers[r["id"]], ask) for r in plan["trials"]]
    return plan, rows, "root"


class Preflight(TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory()))

    def test_observations_stay_separate_from_scores_and_missing_tools(self):
        self.assertFalse(set(p.CHECK_TASKS) & set(SUITES["focus"] + IMPACT))
        batch = check()
        before = encode(batch[1])
        result, = p.diagnose(self.out, {"check": batch, "main": batch})
        self.assertEqual(encode(batch[1]), before)
        self.assertEqual([result[k] for k in ("planned", "first_pass", "compliant", "scope", "scope_n",
                                              "within", "limit_n", "retry_n", "tool_planned")],
                         [3, 3, 3, 2, 2, 1, 1, 0, 0])
        self.assertIn("未测工具", (self.out / "PREFLIGHT.md").read_text(encoding="utf-8"))
        self.assertEqual(from_csv(self.out, "preflight"), [{k: str(v) for k, v in result.items()}])

    def test_invalid_truncated_over_budget_and_public_repair(self):
        over = decode(answer(p.BOUNDED))
        over["answer"]["edits"]["decide"] = "+".join(["1"] * 41)
        hidden_failure = decode(answer(p.BOUNDED))
        hidden_failure["answer"]["after"][0][1] += 1
        batch = check({
            ("next-simple2", "first"): unknown("ok", "```json\n" + answer("next-simple2") + "\n```"),
            ("next-repo2", "first"): unknown("truncated"),
            (p.BOUNDED, "first"): unknown("ok", encode(over)),
            (p.BOUNDED, "retry"): unknown("ok", encode(hidden_failure)),
        })
        result, = p.diagnose(self.out, {"check": batch})
        self.assertEqual([result[k] for k in ("json_errors", "field_errors", "limit_errors")], [1, 0, 1])
        self.assertEqual([result[k] for k in ("observed", "invalid", "truncated", "compliant", "scope_n",
                                              "within", "limit_n", "retry_due", "retry_n", "retry_public",
                                              "retry_pass")], [3, 2, 1, 0, 0, 0, 1, 2, 2, 2, 1])

    def test_unobserved_first_and_retry_empty_edits(self):
        empty = decode(answer(p.BOUNDED))
        empty["answer"]["edits"] = {}
        batch = check({
            ("next-simple2", "first"): unknown("missing"),
            ("next-repo2", "first"): unknown("error"),
            (p.BOUNDED, "first"): unknown("ok", encode(empty)),
            (p.BOUNDED, "retry"): unknown("missing"),
        })
        result, = p.diagnose(self.out, {"check": batch})
        self.assertEqual([result[k] for k in ("observed", "scope", "scope_n", "limit_n", "retry_due", "retry_n")],
                         [1, 0, 1, 0, 1, 0])

    def test_require_real_reads_and_stamps_separately_per_model(self):
        names = ["m1", "m2"]
        plan, book, papers = build(dict(config("probe", p.TOOL_TASKS), models=names,
                                        stage="tools", guarded=False, quick=False))

        def ask(row, phase, paper):
            pages = expected(row["task"])
            obj = {key: book.stamps[key] for key in pages}
            if row["model"] == "m2":
                if row["arm"] == "N":
                    return unknown("error"), []
                if len(pages) == 2:
                    obj = {}
                else:
                    pages = []
            return unknown("ok", encode(dict(answer=obj, ready=True))), list(pages)

        rows = [trial(book, r, papers[r["id"]], ask) for r in plan["trials"]]
        one, two = p.diagnose(self.out, {"check": check(models=names), "tools": (plan, rows, "root")})
        fields = ("tool_observed", "tool_reads", "control_read", "control_read_n", "control_skip",
                  "autonomous_read", "autonomous_read_n", "autonomous_skip")
        self.assertEqual([one[k] for k in fields], [6, 4, 2, 2, 1, 2, 2, 1])
        self.assertEqual([two[k] for k in fields], [3, 1, 0, 2, 1, 0, 0, 0])
