"""Exercise the combined ledger with scored replies, including missing and unmetered work."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import report29
from hosts import counts
from materials29 import build
from paper import SKILLS, decode, encode
from records23 import Reply, unknown
from test_runner28 import answer, config, from_csv
from trials28 import trial


def batch(stage, respond, *, repeats=1, models=("left",), tasks=("edge-money2",)):
    study = {"impact": "impact", "open": "probe"}.get(stage, "main")
    cfg = dict(config(study, list(tasks), repeats), stage=stage, models=list(models), quick=stage == "focus",
               guarded=False, reader="tool" if study == "probe" else "local")
    plan, book, papers = build(cfg)
    rows = []
    for row in plan["trials"]:
        if row["reuse_of"]:
            continue
        result = trial(book, row, papers[row["id"]], respond)
        result["unissued"] = 0
        result["first_unknown"] = int(not result["first_sent"])
        result["retry_unknown"] = int(bool(result["retry_reason"]) and not result["retry_sent"])
        rows.append(result)
    return plan, rows, "record"


def ok(raw):
    return Reply(raw, "ok", counts(dict(input_tokens=12, output_tokens=3)), 100, {}), []


class Report(TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory()))

    def test_balance_and_same_input_flips_across_rounds(self):
        def respond(row, phase, paper):
            if row["arm"] == "V" and row["mode"] == "demand" and row["repeat"] == 2 and phase == "first":
                return ok("{")
            return ok(answer(row["task"]))

        focus = batch("focus", respond, repeats=3)
        report29.deliver(self.out, *focus)
        self.assertEqual(len(from_csv(self.out, "summary")), 21)
        pairs = {(r["left"], r["right"]): r for r in from_csv(self.out, "comparison") if r["dimension"] == "all"}
        self.assertEqual(pairs["fixed-A", "demand-C"]["pairs"], "3")
        self.assertEqual(pairs["demand-A", "demand-C"]["pairs"], "0")
        pair = pairs["demand-V", "demand-C"]
        self.assertEqual([pair[k] for k in ("pairs", "first_wins", "ties", "retry_token_change", "change")],
                         ["3", "1", "3", "-15", "-15"])
        self.assertEqual(pairs["fixed-V", "demand-V"]["first_losses"], "1")
        report29.summarize(self.out, {"focus": focus})
        cells = {r["mode"] + r["arm"]: r for r in from_csv(self.out, "models")}
        self.assertEqual(cells["demandV"]["flip_rate"], "1.0")
        self.assertEqual(cells["fixedV"]["flip_rate"], "0.0")
        self.assertEqual(cells["demandA"]["flip_rate"], "")
        self.assertEqual(cells["demandA"]["retry_tokens"], "")
        self.assertEqual(cells["demandC"]["retry_tokens"], "0")

    def test_missing_receipt_only_excludes_its_own_model_and_block(self):
        def respond(row, phase, paper):
            if row["arm"] == "C" and row["model"] == "left" and row["repeat"] == 1:
                return unknown("missing"), []
            if row["arm"] == "A" and row["model"] == "right" and row["mode"] == "fixed":
                return unknown("truncated"), []
            return ok(answer(row["task"]))

        core = batch("core", respond, repeats=2, models=("left", "right"))
        report29.summarize(self.out, {"core": core})
        groups = from_csv(self.out, "models")
        self.assertEqual(len(groups), 16)
        for cell in groups:
            self.assertEqual(cell["planned"], "1" if cell["model"] == "left" else "2")
            self.assertEqual(cell["all_planned"], "2")
            if cell["arm"] == "C" and cell["model"] == "left":
                self.assertEqual([cell[k] for k in ("all_first_unknown", "all_measured_tokens", "all_tokens", "tokens")],
                                 ["1", "15", "", "15"])
        pair, = [r for r in from_csv(self.out, "pairs")
                 if r["left"] == "fixed-A" and r["right"] == "demand-A" and r["model"] == "right"]
        self.assertEqual([pair[k] for k in ("identical_pairs", "identical_flips", "identical_flip_rate", "change")],
                         ["2", "2", "1.0", ""])

    def test_behavior_diagnostics_do_not_rescue_format_or_truncation(self):
        def respond(row, phase, paper):
            if row["repeat"] == 1:
                return ok("invalid")
            if row["repeat"] == 2:
                return unknown("truncated"), []
            obj = decode(answer(row["task"]))
            if row["repeat"] == 3:
                obj["answer"]["after"][0][1] += 1
            return ok(encode(obj))

        core = batch("core", respond, repeats=4, tasks=("edge-money1",))
        report29.summarize(self.out, {"core": core})
        for row in from_csv(self.out, "models"):
            self.assertEqual([row[k] for k in ("complete_rate", "behavior_rate", "compliant_rate")],
                             ["0.25", "0.5", "0.5"])
            self.assertEqual([row[k] for k in ("invalid", "truncated", "dev_ok", "planned", "tokens_per_success")],
                             ["1", "1", "2", "4", ""])

    def test_stages_and_removal_contrasts_remain_separate(self):
        def respond(row, phase, paper):
            if row["arm"] == "D":
                return unknown("truncated"), []
            return unknown("ok", answer(row["task"])), []

        impact = batch("impact", respond)
        core = batch("core", respond)
        probe = batch("open", lambda *_: ok('{"answer":{},"ready":true}'), tasks=("read1", "read2"))
        report29.deliver(self.out, *probe)
        self.assertIn("无工具负例", (self.out / "REPORT.md").read_text(encoding="utf-8"))
        report29.summarize(self.out, dict(core=core, impact=impact, open=probe))
        self.assertEqual(len(from_csv(self.out, "models")), 18)
        removed = [r for r in from_csv(self.out, "pairs") if r["removed_skill"]]
        self.assertEqual(len(removed), 6)
        self.assertEqual({r["removed_skill"] for r in removed}, set(SKILLS))
        self.assertTrue(all(r["stage"] == "impact" and r["change"] == "" for r in removed))
        self.assertEqual(sum(int(r["wins"]) for r in removed), 2)
        self.assertIn("development-delivery", (self.out / "REPORT.md").read_text(encoding="utf-8"))

    def test_joint_criteria_prevent_spurious_error_improvement(self):
        def respond(row, phase, paper):
            data = decode(answer(row["task"]))
            if row["arm"] == "D":
                return unknown("truncated"), []
            if row["arm"] == "R":
                if row["task"] == "edge-review1":
                    data["answer"]["faults"][-1] = [2, 5]
                else:
                    data["answer"]["edits"].pop("left")
            return ok(encode(data))

        impact = batch("impact", respond, tasks=("edge-review1", "edge-money1"))
        report29.summarize(self.out, dict(impact=impact))
        pairs = {r["left"]: r for r in from_csv(self.out, "pairs") if r["removed_skill"]}
        for mode in ("fixed", "demand"):
            omitted, review = (pairs[mode + "-" + arm] for arm in "DR")
            self.assertEqual(omitted["review_pairs"], "0")
            self.assertEqual(omitted["review_misses_change"], "")
            self.assertEqual(omitted["scope_violations_change"], "")
            self.assertEqual([review[k] for k in ("review_pairs", "review_misses_change", "false_positives_change",
                                                 "scope_pairs", "scope_violations_change")],
                             ["1", "-1", "-1", "1", "-1"])
