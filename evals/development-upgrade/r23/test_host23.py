"""Simulate local adapters and Codex JSONL. No invocation of a real model."""
from copy import deepcopy
import subprocess
import unittest
from unittest.mock import patch

import host23
from paper import encode

START = [dict(type="thread.started", thread_id="private-thread"), dict(type="turn.started")]
MESSAGE = dict(type="item.completed", item=dict(id="reply", type="agent_message", text="answer"))
END = dict(type="turn.completed", usage=dict(input_tokens=42, cached_input_tokens=10, output_tokens=9))
RECONNECT = dict(type="error", message="Reconnecting... 1/5")
TOOL = dict(type="item.started", item=dict(id="cmd", type="command_execution", command="private-command"))


class HostTests(unittest.TestCase):
    def codex(self, events):
        with patch("host23._codex_cli", return_value="\n".join(map(encode, events))) as cli:
            result = host23.request(dict(host="codex", effort="high"), "m", "private-prompt")
            self.assertEqual(cli.call_count, 1)
            args, prompt, _ = cli.call_args.args
            self.assertEqual(prompt, "private-prompt")
            for flag in ("--ignore-user-config", "--ephemeral", "project_doc_max_bytes=0",
                         "read-only", "--model", "m", 'model_reasoning_effort="high"', "-"):
                self.assertIn(flag, args)
        self.assertNotIn("private", encode(result[-1]))
        host23.validate_diag(result[-1], result[2])
        return result

    def test_completed_turn_with_and_without_reconnects(self):
        for errors in ([], [RECONNECT], [dict(RECONNECT, message="Reconnecting… 1/5")],
                       [dict(type="error", message=f"Reconnecting... {n}/5") for n in range(1, 5)]):
            reasoning = dict(type="item.started", item=dict(type="reasoning", id="r"))
            raw, usage, status, diag = self.codex([*START, reasoning, *errors,
                                                 dict(reasoning, type="item.completed"), MESSAGE, END])
            self.assertEqual((raw, usage["input_tokens"], usage["output_tokens"], status),
                             ("answer", 42, 9, "ok"))
            self.assertEqual((diag["error"], diag["reconnects"], diag["terminal"], diag["tool_activity"]),
                             (None, len(errors), "completed", False))
            self.assertEqual(diag["events"]["item.completed"], 2)

    def test_unknown_errors_never_erased(self):
        unknown = [None, dict(type="private-type"), dict(type="turn.failed"), dict(type="error"),
                   dict(RECONNECT, error="private-details"), dict(RECONNECT, message="Reconnecting... 1/5 private"),
                   dict(RECONNECT, message="Reconnecting... 1/0"), dict(RECONNECT, message="Reconnecting... 2/5")]
        for event in unknown:
            with self.subTest(event=event):
                result = self.codex([*START, event, MESSAGE, END])
                self.assertEqual(result[:3], ("", {}, "error"))
                self.assertIsNotNone(result[-1]["error"])
        for events in ([RECONNECT, RECONNECT], [RECONNECT, dict(RECONNECT, message="Reconnecting... 2/9")]):
            self.assertEqual(self.codex([*START, *events, MESSAGE, END])[2], "error")

    def test_earlier_message_errors_and_unrecognized_success_markers_are_fatal(self):
        start = dict(type="item.started", item=dict(MESSAGE["item"], error="private"))
        self.assertEqual(self.codex([*START, start, MESSAGE, END])[2], "error")
        for status in ("success", "succeeded"):
            self.assertEqual(self.codex([*START, MESSAGE, dict(END, status=status)])[2], "error")

    def test_completion_checks_status_on_both_envelope_and_payload(self):
        confirmed = dict(MESSAGE, status="completed", item=dict(MESSAGE["item"], status="completed"))
        final = dict(END, status="completed", turn=dict(status="completed", error=None))
        self.assertEqual(self.codex([*START, confirmed, final])[2], "ok")
        for field, event in (("item", confirmed), ("turn", final)):
            for change in (dict(status="failed"), dict(status="incomplete"), dict(status="cancelled"),
                           dict(status="in_progress"), dict(status=None), dict(status={}),
                           dict(error="private"), dict(incomplete_details={"reason": "private"})):
                for conflict in (dict(event, **change), dict(event, **{field: dict(event[field], **change)})):
                    with self.subTest(field=field, change=change):
                        response = [conflict, final] if field == "item" else [confirmed, conflict]
                        raw, usage, status, diag = self.codex([*START, RECONNECT, *response])
                        self.assertEqual((raw, usage, status), ("", {}, "error"))
                        self.assertEqual(diag["reconnects"], 1)
        for turn in (False, None, [], "private"):
            self.assertEqual(self.codex([*START, MESSAGE, dict(END, turn=turn)])[2], "error")

    def test_tool_remains_visible_even_after_a_fatal_event(self):
        for earlier in (RECONNECT, dict(type="error", message="private host failure"),
                        dict(RECONNECT, message="Reconnecting... 1/" + "9" * 5000)):
            raw, usage, status, diag = self.codex([*START, earlier, TOOL, MESSAGE, END])
            self.assertEqual((raw, usage, status), ("", {}, "error"))
            self.assertTrue(diag["tool_activity"])
            if earlier == RECONNECT:
                self.assertEqual(diag["reconnects"], 1)

    def test_failed_cli_preserves_diagnostics_without_recovering_a_response(self):
        for events, reason in [
            ([*START, RECONNECT, TOOL, dict(type="turn.failed")], "item_or_tool"),
            ([*START, RECONNECT, MESSAGE, END], "cli_exit"),
        ]:
            process = subprocess.CompletedProcess([], 1, "\n".join(map(encode, events)), "private-stderr")
            with patch("subprocess.run", return_value=process):
                raw, usage, status, diag = host23.request(dict(host="codex"), "m", "q")
            self.assertEqual((raw, usage, status), ("", {}, "error"))
            self.assertEqual((diag["error"], diag["reconnects"]), (reason, 1))
            self.assertEqual(diag["tool_activity"], TOOL in events)
            self.assertNotIn("private", encode(diag))
            host23.validate_diag(diag, status)

    def test_bad_json_line_is_counted_even_if_turn_completes(self):
        for bad in ("not JSON", '{"type":"private-type","type":"item.completed"}'):
            lines = [*map(encode, START), bad, encode(MESSAGE), encode(END)]
            with patch("host23._codex_cli", return_value="\n".join(lines)):
                raw, usage, status, diag = host23.request(dict(host="codex"), "m", "text")
            self.assertEqual((raw, usage, status), ("", {}, "error"))
            self.assertEqual(diag["events"]["other"], 1)
            host23.validate_diag(diag, status)
            self.assertNotIn("private", encode(diag))

    def test_unclosed_or_mixed_turns(self):
        events = [*START, RECONNECT, MESSAGE, END]
        open_item = dict(type="item.started", item=dict(type="reasoning", id="r"))
        for bad in ([], events[:-1], events + events, [*events, RECONNECT], [*events, END],
                    [RECONNECT, *START, MESSAGE, END], [*START, dict(RECONNECT, thread_id="another"), MESSAGE, END],
                    [*START, RECONNECT, MESSAGE, dict(END, error="private")],
                    [*START, RECONNECT, END], [*START, RECONNECT, open_item, MESSAGE, END],
                    [*START, RECONNECT, MESSAGE, MESSAGE, END], [*START, RECONNECT, MESSAGE, dict(type="turn.failed")],
                    [*START, RECONNECT, dict(MESSAGE, thread_id="another"), END],
                    [START[0], dict(START[1], turn_id="first"), RECONNECT, MESSAGE, dict(END, turn_id="second")]):
            self.assertEqual(self.codex(bad)[:3], ("", {}, "error"))

    def test_receipt_rejects_malformed_or_contradictory_diagnostics(self):
        diag = self.codex([*START, RECONNECT, MESSAGE, END])[-1]
        for change in (dict(unknown="private"), dict(tool_activity=True), dict(terminal="failed"),
                       dict(reconnects=0), dict(reconnects=True), dict(error="unknown"),
                       dict(events={"private": 3}), dict(events={"error": True}),
                       dict(events={**diag["events"], "other": 1})):
            with self.assertRaises(ValueError):
                host23.validate_diag(dict(diag, **change), "ok")
        for status in ("error", "truncated"):
            with self.assertRaises(ValueError):
                host23.validate_diag(diag, status)
        host23.validate_diag(host23.diagnostics(), "truncated")
        host23.validate_diag(host23.diagnostics(error="host_error"), "error")

    def test_usage_after_reconnect_requires_both_totals(self):
        for usage in (None, {}, {"input_tokens": 2}, {"input_tokens": True, "output_tokens": 3},
                      {"input_tokens": 4, "output_tokens": 2, "reasoning_output_tokens": 3}):
            self.assertEqual(self.codex([*START, RECONNECT, MESSAGE, dict(END, usage=usage)])[2], "error")
        _, usage, status, _ = self.codex([*START, MESSAGE, dict(type="turn.completed")])
        self.assertEqual(status, "ok")
        self.assertIsNone(usage["input_tokens"])

    def test_ollama_rejects_conflicting_completion_and_excess_usage(self):
        config = dict(host="ollama", environment=dict(digests={"m": "a" * 64}), max_output=128)
        tags = dict(models=[dict(name="m", digest="a" * 64)])
        msg = dict(role="assistant", content="answer")
        done = dict(model="m", done=True, done_reason="stop", message=msg)
        for reply in [dict(done, status="failed"), dict(done, message=dict(msg, status="incomplete")),
                      dict(done, message=dict(msg, error="private")), dict(done, eval_count=129)]:
            with self.subTest(reply=reply), patch("hosts.api", side_effect=[tags, reply]):
                result = host23.request(config, "m", "q")
                self.assertEqual(result[:3], ("", {}, "error"))
                self.assertNotIn("private", encode(result[-1]))

    def test_ollama_local_weights_budget_and_truncation(self):
        config = dict(host="ollama", environment=dict(digests={"m": "a" * 64}), max_output=4096)
        tags = dict(models=[dict(name="m", digest="a" * 64)])
        response = dict(model="m", done=True, done_reason="length", message=dict(content="partial"),
                        prompt_eval_count=123, eval_count=4096)
        with patch("hosts.api", side_effect=[tags, response]) as api:
            text, usage, status, _ = host23.request(config, "m", "q")
            self.assertEqual((text, usage["output_tokens"], status), ("partial", 4096, "truncated"))
            route, body = api.call_args.args
            self.assertEqual((route, body["options"]["num_predict"], body["keep_alive"]), ("chat", 4096, 0))
            self.assertEqual(body["messages"], [dict(role="user", content="q")])
        for cap in (True, 0, -1, 16384, 1.5):
            with patch("hosts.api") as api:
                self.assertEqual(host23.request(dict(config, max_output=cap), "m", "q")[2], "error")
                api.assert_not_called()
        for change in ({"digest": "b" * 64}, {"remote_host": "private-host"}):
            changed = deepcopy(tags)
            changed["models"][0].update(change)
            with patch("hosts.api", return_value=changed) as api:
                self.assertEqual(host23.request(config, "m", "q")[2], "error")
                self.assertEqual(api.call_count, 1)
        with patch("hosts.api", side_effect=[tags, dict(response, done_reason="stop",
                                                       message=dict(content="x", tool_calls=[{}]))]):
            result = host23.request(config, "m", "q")
            self.assertTrue(result[-1]["tool_activity"])
            self.assertEqual(result[2], "error")

    def test_host_exception_privacy_interrupt_and_command_compatibility(self):
        config = dict(host="command")
        with patch("hosts.request", return_value=("ok", {}, "ok")):
            self.assertEqual(host23.request(config, "m", "q")[:3], ("ok", {}, "ok"))
        for exc in (RuntimeError("private"), subprocess.TimeoutExpired("private", 600), UnicodeError("private")):
            with patch("hosts.request", side_effect=exc):
                result = host23.request(config, "m", "q")
                self.assertEqual(result[:3], ("", {}, "error"))
                self.assertNotIn("private", encode(result[-1]))
        with patch("hosts.request", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            host23.request(config, "m", "q")


if __name__ == "__main__":
    unittest.main()
