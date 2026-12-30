"""Offline native events. The 0.178.0 variants are simulations, not recovered transcripts."""
from copy import deepcopy
import unittest

import bootstrap31
import host23
from paper import decode, encode
import transport31
import transport28


VERSION = "codex-cli 0.178.0"
LEGACY = "codex-cli 0.172.0-alpha.2"
START = [dict(type="thread.started", thread_id="private-thread"), dict(type="turn.started")]
ANSWER = dict(type="item.completed", item=dict(id="private-msg", type="agent_message", text="OK"))
END = dict(type="turn.completed", usage=dict(input_tokens=17, cached_input_tokens=0, output_tokens=1))


def stream(events):
    return "\n".join(map(encode, events))


def fallback(first=2, dots="..."):
    notices = [dict(type="error", message=f"Reconnecting{dots} {n}/5 (request timed out)")
               for n in range(first, 6)]
    warning = dict(type="error", id="private-warning", severity="warning",
                   message="Falling back from WebSockets to HTTPS transport. request timed out")
    return deepcopy([*START, *notices, dict(type="item.completed", item=warning), ANSWER, END])


class TransportTests(unittest.TestCase):
    def run_trace(self, events, code=0, version=VERSION):
        saved = transport31.capture(stream(events), code, version)
        self.assertEqual(saved.keys(), {"answer", "events", "returncode"})
        self.assertNotIn("private", encode(saved))
        result = transport31.replay(decode(encode(saved)), version)
        self.assertEqual(result.keys(), {"raw", "status", "usage", "reason", "diag"})
        host23.validate_diag(result["diag"], result["status"])
        self.assertNotIn("private", encode(result))
        if result["status"] == "error":
            self.assertEqual((result["raw"], result["usage"]), ("", {}))
            self.assertTrue(result["reason"])
        else:
            self.assertEqual((result["raw"], result["status"], result["reason"]), ("OK", "ok", ""))
        return result

    def test_phase_and_nested_identifiers(self):
        draft = dict(ANSWER, item=dict(ANSWER["item"], id="private-early", phase="commentary"))
        final = dict(ANSWER, item=dict(ANSWER["item"], phase="final_answer"))
        self.assertEqual(self.run_trace([*START, draft, final, END])["status"], "ok")
        for patch in (dict(phase="other"), dict(phase="commentary"), dict(thread_id="private-new"),
                      dict(turn_id="private-wrong")):
            message = dict(ANSWER, item=dict(ANSWER["item"], **patch))
            events = [START[0], dict(START[1], turn_id="private-correct"), message, END]
            self.assertEqual(self.run_trace(events)["status"], "error")
        started = dict(draft, type="item.started")
        same = dict(final, item=dict(final["item"], id=draft["item"]["id"]))
        self.assertEqual(self.run_trace([*START, started, same, END])["status"], "error")

    def test_plain_completed_turn(self):
        result = self.run_trace([*START, ANSWER, END])
        self.assertEqual(result["usage"], dict(END["usage"], reasoning_output_tokens=None))
        self.assertEqual(self.run_trace([*START, ANSWER, dict(type="turn.completed")])["status"], "ok")

    def test_legacy_and_reconstructed_timeouts(self):
        legacy = fallback()
        del legacy[-3]["item"]["severity"]
        self.assertEqual(self.run_trace(legacy, version=LEGACY)["status"], "ok")
        self.assertEqual(self.run_trace(legacy)["status"], "error")
        for first, dots in ((2, "..."), (2, "…"), (1, "...")):
            events = fallback(first, dots)
            if first == 1 or dots == "…":
                with self.assertRaisesRegex(host23.Rejected, "turn_event"):
                    transport28.parse(stream(events), VERSION, None, [], host23.diagnostics("incomplete"))
            result = self.run_trace(events)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["diag"]["reconnects"], 6 - first)
            self.assertEqual(result["diag"]["events"], {"thread.started": 1, "turn.started": 1,
                             "item.completed": 2, "error": 6 - first, "turn.completed": 1})

    def test_same_metadata_only_and_both_completion_levels(self):
        events = fallback()
        for event in events:
            event.update(thread_id="private-thread", turn_id="private-turn")
        events[-3].update(status="completed")
        events[-3]["item"].update(status="completed")
        events[-1].update(turn=dict(id="private-turn", status="completed", error=None))
        self.assertEqual(self.run_trace(events)["status"], "ok")
        for index, changes in ((2, dict(turn_id="private-other")), (-3, dict(thread_id="private-other")),
                               (-2, dict(turn_id=1)), (-1, dict(turn=dict(id="private-other")))):
            altered = deepcopy(events)
            altered[index].update(changes)
            self.assertEqual(self.run_trace(altered)["reason"], "turn_identity")
        for index, key in ((-3, "item"), (-2, "item"), (-1, "turn")):
            for fields in (dict(status="failed"), dict(status=None), dict(status="in_progress"),
                           dict(incomplete_details={}), dict(error="private-error")):
                for nested in (False, True):
                    altered = deepcopy(events)
                    if index == -2:
                        altered[index]["item"]["text"] = "private-incomplete-draft"
                    target = altered[index][key] if nested else altered[index]
                    target.update(fields)
                    with self.subTest(index=index, fields=fields, nested=nested):
                        self.assertEqual(self.run_trace(altered)["status"], "error")

    def test_plain_retry_sequence_requires_post_retry_message(self):
        first = dict(type="error", message="Reconnecting… 1/5")
        second = dict(type="error", message="Reconnecting... 2/5")
        reasoning = dict(type="item.completed", item=dict(type="reasoning", id="private-r", text="private"))
        events = [*START, dict(reasoning, type="item.started"), first, second, reasoning, ANSWER, END]
        self.assertEqual(self.run_trace(events)["status"], "ok")
        for middle in ([second, ANSWER], [first, first, ANSWER], [first, reasoning, second, ANSWER],
                       [first, dict(second, message="Reconnecting… 2/6"), ANSWER], [ANSWER, first],
                       [dict(first, message="Reconnecting... 1/5 (private)"), ANSWER],
                       [dict(first, message="Reconnecting... 1/" + "9" * 5000), ANSWER]):
            self.assertEqual(self.run_trace([*START, *middle, END])["status"], "error")

    def test_same_histogram_different_evidence(self):
        events = fallback()
        good = self.run_trace(events)
        for index, patch in ((2, dict(message="Reconnecting... 2/5 (private)")),
                             (3, dict(message="Reconnecting... 2/5 (request timed out)")),
                             (3, dict(detail="private")),
                             (5, dict(message="Reconnecting... 5/7 (request timed out)")),
                             (6, dict(severity="error")), (6, dict(message="private-warning")),
                             (6, dict(message=events[6]["item"]["message"] + " private")),
                             (6, dict(extra="private")), (6, dict(id="private-msg")),
                             (7, dict(text="  ")), (8, dict(usage={}))):
            altered = deepcopy(events)
            altered[index].get("item", altered[index]).update(patch)
            bad = self.run_trace(altered)
            self.assertEqual(bad["status"], "error")
            self.assertEqual(good["diag"]["events"], bad["diag"]["events"])
        for e in events[2:6]:
            e["message"] = "private-error"
        self.assertEqual(self.run_trace(events)["diag"], dict(good["diag"], reconnects=0, error="turn_event"))

    def test_partial_moved_repeated_and_interrupted(self):
        events = fallback()
        for length in range(len(events)):
            self.assertEqual(self.run_trace(events[:length])["status"], "error")
        for altered in (events[:5] + events[6:], events[:6] + events[7:], events[:6] + events[5:],
                        events[:7] + events[6:], events[:6] + [ANSWER, events[6], END],
                        events + events, events + [dict(type="turn.failed")], [*START, events[6], ANSWER, END]):
            self.assertEqual(self.run_trace(altered)["status"], "error")
        for code in (1, -9):
            result = self.run_trace(events, code)
            self.assertEqual((result["reason"], result["diag"]["terminal"]), ("cli_exit", "completed"))

    def test_usage_invalid_incomplete_and_bounds(self):
        for usage, reason in ((None, "usage_invalid"), (dict(input_tokens=1), "usage_incomplete"),
                              (dict(input_tokens=1, output_tokens=False), "usage_invalid"),
                              (dict(input_tokens=2**63, output_tokens=2), "usage_invalid"),
                              (dict(input_tokens=1, output_tokens="private"), "usage_invalid"),
                              (dict(input_tokens=1, output_tokens=3, cached_input_tokens=2), "usage_inconsistent"),
                              (dict(input_tokens=0, output_tokens=0, reasoning_output_tokens=1),
                               "usage_inconsistent"),
                              (dict(input_tokens=2**63 - 1, output_tokens=0), "")):
            result = self.run_trace([*fallback()[:-1], dict(END, usage=usage)])
            self.assertEqual(result["reason"], reason)

    def test_reused_open_or_out_of_order_items(self):
        start = dict(ANSWER, type="item.started")
        update = dict(ANSWER, type="item.updated")
        reasoning = dict(ANSWER, item=dict(ANSWER["item"], type="reasoning"))
        unclosed = dict(start, item=dict(start["item"], id="private-open"))
        self.assertEqual(self.run_trace([*START, start, update, ANSWER, END])["status"], "ok")
        for items in ([ANSWER, ANSWER], [start, start, ANSWER], [update, ANSWER], [start, reasoning],
                      [start], [ANSWER, update], [ANSWER, unclosed]):
            self.assertEqual(self.run_trace([*START, *items, END])["status"], "error")

    def test_fatal_event_cannot_mask_tool_or_leak_it(self):
        unknown = dict(type="error", message="private-failure")
        for tool in (dict(type="item.started", item=dict(type="command_execution", command="private-command")),
                     dict(type="mcp_tool_call", args="private-arguments"),
                     dict(ANSWER, item=dict(ANSWER["item"], text="private-call", tool_calls=["private"])),
                     dict(type="turn.started", turn=dict(tool_calls=["private"]))):
            result = self.run_trace([*START, unknown, ANSWER, tool, END], 1)
            self.assertEqual(result["reason"], "tool_activity")
            self.assertTrue(result["diag"]["tool_activity"])

    def test_projection_is_redacted_and_replay_recomputes(self):
        early = dict(ANSWER, item=dict(ANSWER["item"], id="private-first", text="private-draft"))
        final = dict(ANSWER, item=dict(ANSWER["item"], text="  final answer\n"))
        trace = [*START, early, final, dict(END, usage=dict(END["usage"], private="private-extra"))]
        saved = transport31.capture(stream(trace), 0, VERSION)
        self.assertEqual(saved["answer"], "  final answer\n")
        self.assertNotIn("final answer", encode(saved["events"]))
        self.assertNotIn("private", encode(saved))
        before = deepcopy(saved)
        self.assertEqual(transport31.replay(saved, VERSION)["raw"], saved["answer"])
        self.assertEqual(saved, before)
        for altered in (dict(saved, status="ok"), dict(saved, returncode=False), dict(saved, events=[None]),
                        dict(saved, events=[*saved["events"][:-1], dict(saved["events"][-1], message="private")])):
            self.assertEqual(transport31.replay(altered, VERSION)["reason"], "invalid_record")
        saved["events"][3]["ref"] = saved["events"][2]["ref"]
        self.assertEqual(transport31.replay(saved, VERSION)["reason"], "item_identity")

    def test_json_decode_and_unrecognized_events_fail_closed(self):
        for line in ('{"type":"error","type":"private"}', "private", "NaN", "[]", '{"type":[]}', "null"):
            raw = "\n".join((stream(START), line, stream([ANSWER, END])))
            saved = transport31.capture(raw, 0, VERSION)
            self.assertNotIn("private", encode(saved))
            result = transport31.replay(saved, VERSION)
            self.assertEqual(result["diag"]["events"]["other"], 1)
            self.assertIn(result["reason"], ("invalid_json", "unknown_event"))


if __name__ == "__main__":
    unittest.main()
