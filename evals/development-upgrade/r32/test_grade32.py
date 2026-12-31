"""Real R31 event projections with substitute answers. Never reconstruct private replies."""
from copy import deepcopy
import unittest

from bootstrap32 import HERE
import campaign31
import grade32
import journal31
from paper import encode
from records23 import load
from replay31 import archived_guides
from test_runner28 import answer
from test_transport31 import fallback, stream
import transport31


def receipt(projection, text):
    saved = dict(events=deepcopy(projection["events"]), answer=text, returncode=projection["returncode"])
    return dict(saved=saved, ns=projection["ns"], failure="")


class GradeTests(unittest.TestCase):
    @classmethod
    @archived_guides()
    def setUpClass(cls):
        meta = load(HERE / "history/status.json")
        cls.projections = load(HERE / "history/events.json")
        cls.version = meta["version"]
        _, cls.trials = campaign31.build(meta["model"], cls.version, meta["revision"],
                                         meta["seed"], campaign31.BLOCKS)
        cls.fixed = cls.trials[3]

    def setUp(self):
        self.receipt = receipt(self.projections[3], answer("plus-money2"))
        self.saved = self.receipt["saved"]
        self.events = self.saved["events"]

    def test_original_projection_and_official_decision_are_unchanged(self):
        before = deepcopy(self.receipt)
        official = campaign31.evaluate(self.fixed, self.receipt, self.version)
        self.assertEqual((official[0]["status"], official[0]["reason"]), ("error", "unknown_error"))
        row, safe = grade32.evaluate(self.fixed, self.receipt, self.version)
        self.assertEqual(self.receipt, before)
        self.assertEqual(official, campaign31.evaluate(self.fixed, self.receipt, self.version))
        self.assertEqual(safe, self.projections[3])
        self.assertEqual((row["transport"], row["reason"]), ("warning", "unknown_error"))
        self.assertEqual((row["status"], row["complete"], row["unlimited_pass"]), ("ok", 1, 1))
        self.assertEqual((row["reconnects"], row["notice_count"]), (2, 4))
        self.assertEqual((row["usage_tokens"], row["tokens"]), (13991, 13991))
        self.assertFalse(journal31.stop(row))

    def test_known_fallback_keeps_every_legacy_field(self):
        for trial, projection in zip(self.trials[:3], self.projections[:3], strict=True):
            data = receipt(projection, answer(trial.row["task"]))
            old, _ = campaign31.evaluate(trial, data, self.version)
            row, safe = grade32.evaluate(trial, data, self.version)
            self.assertEqual(safe, projection)
            self.assertEqual({k: row[k] for k in old}, old)
            self.assertEqual((row["transport"], row["notice_count"], row["reconnects"]), ("ok", 4, 4))
            self.assertEqual(row["usage_tokens"], row["tokens"])

    def test_warning_neither_excuses_an_invalid_answer_nor_triggers_a_retry(self):
        self.saved["answer"] = "private-invalid"
        row, safe = grade32.evaluate(self.fixed, self.receipt, self.version)
        self.assertEqual((row["transport"], row["status"], row["failure_origin"]), ("warning", "invalid", "model"))
        self.assertEqual((row["complete"], row["calls"], row["retry_sent"]), (0, 1, False))
        self.assertFalse(journal31.stop(row))
        self.assertNotIn("private-", encode([row, safe]))

    def test_both_complete_sequences_allow_unknown_suffixes_without_exporting_them(self):
        for first, unknown, dots in ((1, (1, 3), "…"), (2, (4, 5), "..."), (2, (2,), "…")):
            raw = fallback(first, dots)
            for n in unknown:
                raw[2 + n - first]["message"] = f"Reconnecting{dots} {n}/5 (private-diagnostic)"
            if first == 2:
                raw[-3]["item"]["message"] = "Falling back from WebSockets to HTTPS transport. private-diagnostic"
            raw[-2]["item"].update(phase="final_answer", text=self.saved["answer"])
            raw[-1]["usage"] = self.events[-1]["usage"]
            captured = transport31.capture(stream(raw), 0, self.version)
            if unknown == (4, 5):
                self.assertEqual(captured, self.saved)
            row, safe = grade32.evaluate(self.fixed, dict(self.receipt, saved=captured), self.version)
            self.assertEqual(row["transport"], "warning")
            self.assertEqual((row["notice_count"], row["reconnects"]), (6 - first, 6 - first - len(unknown)))
            self.assertNotIn("private-", encode([row, safe]))

    def rejected(self, events):
        saved = dict(self.saved, events=events)
        row, safe = grade32.evaluate(self.fixed, dict(self.receipt, saved=saved), self.version)
        self.assertTrue(journal31.stop(row))
        self.assertEqual((row["transport"], row["status"], row["complete"]), ("error", "error", 0))
        self.assertIsNone(row["tokens"])
        self.assertNotIn("answer", safe)
        return row

    def test_out_of_order_partial_repeated_and_ambiguous_terminals(self):
        events = self.events
        for i in range(len(events)):
            with self.subTest(index=i):
                self.rejected(events[:i] + events[i + 1:])
                self.rejected(events[:i + 1] + events[i:])
                if i:
                    self.rejected(events[:i - 1] + [events[i], events[i - 1]] + events[i + 1:])
        self.assertIsNone(self.rejected(events + events)["usage_tokens"])
        self.assertIsNone(self.rejected(events[:-1])["usage_tokens"])
        self.rejected(events + [dict(type="turn.failed")])

    def test_other_turn_or_thread_cannot_contribute_usage(self):
        for key in ("thread", "turn", "nested_turn"):
            with self.subTest(key=key):
                events = self.events[:-1] + [dict(self.events[-1], **{key: 2})]
                self.assertIsNone(self.rejected(events)["usage_tokens"])

    def test_near_misses_cannot_promote_unknown_errors(self):
        for index, patch in (
                (0, dict(thread=0)), (2, dict(notice="retry")), (3, dict(ellipsis=True)),
                (4, dict(number=3)), (4, dict(notice="unknown_error")), (4, dict(extra=True)),
                (5, dict(limit=6)), (5, dict(turn=2)), (6, dict(severity="error")),
                (6, dict(severity="absent")), (6, dict(warning="unknown_warning")),
                (6, dict(extra=True)), (6, dict(ref=2)), (6, dict(item_status="incomplete")),
                (6, dict(phase="other")), (7, dict(status="cancelled")),
                (7, dict(has_text=False)), (7, dict(ref=1)), (7, dict(phase="commentary")),
                (7, dict(tool_calls=True)), (7, dict(nested_thread=2)), (7, dict(incomplete_details=True)),
                (8, dict(error=True)), (8, dict(turn_ref=2)), (8, dict(turn_status="failed"))):
            with self.subTest(index=index, patch=patch):
                altered = deepcopy(self.events)
                altered[index].update(patch)
                self.rejected(altered)
        no_unknown = deepcopy(self.events)
        for event in no_unknown[2:6]:
            event["notice"] = "timeout"
        self.rejected(no_unknown)
        del self.events[7]["phase"]
        self.rejected(self.events)
        self.saved["answer"] = " "
        self.rejected(self.projections[3]["events"])

    def test_refusals_retain_separate_validated_terminal_usage(self):
        self.saved["returncode"] = -1
        self.receipt["failure"] = "timeout"
        row = self.rejected(self.events)
        self.assertEqual(row["reason"], "timeout")
        self.assertEqual((row["usage_input"], row["usage_output"], row["usage_tokens"]), (13832, 159, 13991))
        self.assertEqual((row["usage_cached"], row["usage_reasoning"]), (7424, 45))
        self.receipt["failure"] = ""
        self.assertEqual(self.rejected(self.events)["reason"], "cli_exit")
        self.saved["returncode"] = 0
        self.events[4].update(notice="unknown_error", number=0, limit=0)
        row = self.rejected(self.events)
        self.assertEqual((row["reconnects"], row["notice_count"], row["usage_tokens"]), (2, 3, 13991))

    def test_mixed_notices_need_complete_consistent_usage(self):
        usage = self.events[-1]["usage"]
        for value in (None, {}, dict(input_tokens=1), dict(usage, output_tokens=-1),
                      dict(usage, cached_input_tokens=99999), dict(usage, reasoning_output_tokens=160)):
            self.events[-1]["usage"] = value
            self.assertIsNone(self.rejected(self.events)["usage_tokens"])
        self.events[-1]["usage"] = dict(usage, reasoning_output_tokens=None)
        self.assertEqual(self.rejected(self.events)["usage_tokens"], 13991)

    def test_unsafe_receipt_is_rejected_before_export(self):
        for patch in (dict(ns=False), dict(failure="private"), dict(failure="timeout"),
                      dict(saved=dict(self.saved, returncode=False)), dict(saved=dict(self.saved, answer=None))):
            with self.assertRaises(ValueError):
                grade32.evaluate(self.fixed, dict(self.receipt, **patch), self.version)
        for index, patch in ((1, dict(message="private")), (3, dict(notice="private")),
                             (6, dict(severity="private")), (8, dict(usage=dict(input_tokens="private")))):
            altered = deepcopy(self.receipt)
            altered["saved"]["events"][index].update(patch)
            with self.assertRaises(ValueError):
                grade32.evaluate(self.fixed, altered, self.version)


if __name__ == "__main__":
    unittest.main()
