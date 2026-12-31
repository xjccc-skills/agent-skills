"""Exercise the public retry gate, independent evidence and both report scopes offline."""
from copy import deepcopy
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from materials23 import Materials
from records23 import Reply, unknown
from report23 import compare, deliver, metrics
from test_grading23 import REFERENCES, submit
from trials23 import trial


def simulate(task, *replies, arm="C", dynamic=False, retry=True):
    docs = Materials(dict(tasks=[task], dynamic=dynamic, retry=retry))
    row = dict(model="offline", task=task, arm=arm, repeat=1)
    answers = iter(replies)

    def ask(row, phase, paper):
        value = next(answers)
        if isinstance(value, Reply):
            return value
        usage = dict(input_tokens=9, output_tokens=2, cached_input_tokens=3, reasoning_output_tokens=1)
        return Reply(value, "ok", usage, 1, {})

    return trial(docs, row, docs.opening(task, arm), ask)


def stale_proof():
    answer = deepcopy(REFERENCES["proof2"])
    answer["evidence"]["retry"].append(13)
    return answer


class MetricsTests(unittest.TestCase):
    def test_hidden_evidence_does_not_trigger_retry_or_change_other_components(self):
        review = deepcopy(REFERENCES["review2"])
        review["findings"]["E"] = [3, 2, 3, 2]
        first = simulate("review2", submit(review))
        second = simulate("proof2", submit(stale_proof(), ready=False))
        self.assertEqual((first["detection"], second["decision"]), (1, 1))
        totals = metrics([first, second, simulate("db1", submit(REFERENCES["db1"]))], True)
        self.assertEqual((totals["retry"], totals["no_retry_failed"], totals["retry_unresolved"]), (0, 2, 0))
        for p in ("first_", ""):
            self.assertEqual((totals[p + "public_only"], totals[p + "missed"]), (2, 2))
            self.assertEqual(totals[p + "public_only_rate"], 0.666667)
            self.assertEqual((totals[p + "evidence"], totals[p + "evidence_n"]), (0, 2))
            self.assertEqual((totals[p + "false_ready"], totals[p + "declared"]), (1, 2))
            self.assertEqual(totals[p + "false_ready_rate"], 0.5)

    def test_public_retry_can_leave_hidden_errors_or_unscored_answers(self):
        bad = submit(dict(REFERENCES["proof2"], count=0))
        unresolved = simulate("proof2", bad, submit(stale_proof()))
        recovered = simulate("proof2", submit({}), submit(REFERENCES["proof2"]))
        truncated = simulate("proof2", bad, unknown("truncated"))
        totals = metrics([unresolved, recovered, truncated], True)
        self.assertEqual((totals["first_public_only"], totals["public_only"]), (0, 1))
        self.assertEqual((totals["first_evidence"], totals["evidence"], totals["evidence_n"]), (2, 1, 2))
        self.assertEqual((totals["first_false_ready"], totals["first_false_ready_unscored"]), (3, 1))
        self.assertEqual((totals["false_ready"], totals["false_ready_unscored"]), (1, 0))
        self.assertEqual((totals["first_dev_unscored"], totals["dev_unscored"]), (1, 1))
        self.assertEqual((totals["recovered"], totals["retry_unresolved"], totals["retry_unscored"]), (1, 1, 1))
        self.assertEqual((totals["retry"], totals["no_retry_failed"]), (3, 0))
        self.assertEqual((totals["first_rate"], totals["complete_rate"]), (0, 0.333333))
        self.assertIsNone(totals["tokens"])

    def test_selection_never_becomes_a_scored_development_answer(self):
        route = simulate("route3", '{"pages":[]}', retry=False)
        self.assertEqual(route["omitted_pages"], 1)
        failed = simulate("proof2", "oops", dynamic=True)
        for row in (route, failed):
            totals = metrics([row], False)
            self.assertEqual((totals["planned"], totals["complete"], totals["first_sent"]), (1, 0, 0))
            self.assertEqual((totals["dev_ok"], totals["dev_unscored"], totals["no_retry_failed"]), (0, 0, 0))
            for key in ("missed", "public_only_rate", "false_ready_rate", "evidence_rate", "dev_retry_rate"):
                self.assertIsNone(totals[key])

    def test_disabling_retry_does_not_turn_public_failures_into_hidden_failures(self):
        bad = submit(dict(REFERENCES["proof2"], count=0), ready=False)
        totals = metrics([simulate("proof2", bad, retry=False)], False)
        self.assertEqual((totals["no_retry_failed"], totals["public_only"], totals["retry_unresolved"]), (1, 0, 0))
        self.assertEqual(totals["evidence_rate"], 1)
        self.assertIsNone(totals["false_ready_rate"])
        self.assertIsNone(totals["retry_rate"])

    def test_unsent_first_does_not_erase_another_duration_or_impute_unknowns(self):
        selection_failed = simulate("proof2", "oops", dynamic=True)
        first = simulate("proof2", submit(REFERENCES["proof2"]))
        totals = metrics([first, selection_failed], True)
        self.assertEqual((totals["first_sent"], totals["first_tokens"], totals["first_seconds"]), (1, 11, 1e-9))
        self.assertIsNone(metrics([selection_failed], True)["first_seconds"])
        self.assertIsNone(metrics([selection_failed, dict(first, first_ns=None)], True)["first_seconds"])
        self.assertEqual((totals["tokens"], totals["seconds"]), (22, 2e-9))
        missing = simulate("proof2", unknown("truncated"))
        totals = metrics([first, missing, selection_failed], True)
        self.assertEqual(totals["first_sent"], 2)
        self.assertIsNone(totals["first_seconds"])
        self.assertIsNone(totals["first_tokens"])

    def test_release_and_hold_use_their_own_gradable_opportunities(self):
        rows = [
            simulate("proof2", submit(REFERENCES["proof2"])),
            simulate("proof2", submit(dict(REFERENCES["proof2"], release=True))),
            simulate("proof3", submit(REFERENCES["proof3"])),
            simulate("proof3", submit(dict(REFERENCES["proof3"], release=False))),
            simulate("proof3", "oops", retry=False),
            simulate("proof2", "oops", dynamic=True),
        ]
        for mask in range(1 << len(rows)):
            selected = [bool(mask & (1 << i)) for i in range(len(rows))]
            totals = metrics([r for i, r in enumerate(rows) if selected[i]], True)
            for key, index in (("false_release", 0), ("false_hold", 2)):
                count = sum(selected[index:index + 2])
                errors = int(selected[index + 1])
                with self.subTest(mask=mask, key=key):
                    self.assertEqual(totals[key + "_n"], count)
                    self.assertEqual(totals[key], errors if count else None)
                    self.assertEqual(totals[key + "_rate"], errors / count if count else None)

    def test_reports_and_comparison_use_same_denominators_and_stage_costs(self):
        good = submit(REFERENCES["proof2"])
        bad = submit(stale_proof())
        fixed = [simulate("proof2", bad, arm=a) for a in "ABC"]
        dynamic = [simulate("proof2", good, arm="A", dynamic=True),
                   simulate("proof2", "oops", arm="B", dynamic=True),
                   simulate("proof2", '{"pages":["decision"]}', submit({}), good, dynamic=True)]
        out = Path(self.enterContext(TemporaryDirectory()))
        config = dict(models=["offline"], tasks=["proof2"], retry=True, repeats=1)
        deliver(out, dict(config=config, study="dynamic", fingerprint="test"), dynamic, "root")
        compare(out, fixed, dynamic, config, ["fixed", "dynamic"])
        with (out / "breakdown.csv").open(encoding="utf-8") as f:
            totals = next(r for r in csv.DictReader(f) if r["dimension"] == "all" and r["arm"] == "C")
        with (out / "comparison.csv").open(encoding="utf-8") as f:
            groups = {r["arm"]: r for r in csv.DictReader(f) if not r["model"]}
        self.assertEqual(groups["B"]["dynamic_evidence_rate"], "")
        self.assertEqual(groups["C"]["fixed_public_only_rate"], "1.0")
        for k in ("first_false_ready", "dev_ok", "evidence_rate", "recovered", "select_tokens",
                  "false_release_n", "false_release_rate", "false_hold_n", "false_hold_rate",
                  "first_tokens", "retry_tokens", "tokens"):
            self.assertEqual(groups["C"]["dynamic_" + k], totals[k])
        for name in ("REPORT.md", "COMPARISON.md"):
            text = (out / name).read_text(encoding="utf-8")
            self.assertIn("仅隐藏失分", text)
            self.assertIn("错误声明", text)
            self.assertIn("错误放行 / 应拦截", text)
            self.assertIn("| 0/1 | — |", text)
            self.assertIn("| 11 | 11 | 11 | 33 |", text)


if __name__ == "__main__":
    unittest.main()
