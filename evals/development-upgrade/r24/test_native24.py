"""Exercise a real private stdio guide server behind simulated CLI events."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import native24
import host23
from paper import encode


PAGES = {"limits": "private fee", "state": "private state", "other": "private unused"}
WANTED = ["state", "limits"]
START = [{"type": "thread.started", "thread_id": "private"}, {"type": "turn.started"}]
MESSAGE = dict(type="item.completed", item=dict(id="reply", type="agent_message", text="answer"))
END = dict(type="turn.completed", usage=dict(input_tokens=17, output_tokens=4, cached_input_tokens=6))
ITEM = dict(id="reader", type="mcp_tool_call", server="guides", tool="read_guides", arguments={"pages": WANTED})
OPEN = dict(type="item.started", item=dict(ITEM, status="in_progress", result=None))
RESULT = {"content": [{"type": "text", "text": "[state]\nprivate state\n\n[limits]\nprivate fee"}]}
CLOSE = dict(type="item.completed", item=dict(ITEM, status="completed", result=RESULT))


def rpc(n, method, **params):
    return dict(jsonrpc="2.0", id=n, method=method, params=params)


def invoke_tool(keys):
    return rpc(3, "tools/call", name="read_guides", arguments={"pages": keys})


class NativeTests(unittest.TestCase):
    def run_stub(self, events, log=([], WANTED), calls=None):
        def cli(args, prompt, diag):
            self.assertEqual(prompt, "work")
            self.assertIn("--ephemeral", args)
            self.assertIn("--ignore-user-config", args)
            self.assertIn("read-only", args)
            self.assertIn('model_reasoning_effort="high"', args)
            self.assertNotIn("private", encode(args))
            config = dict(args[i + 1].split("=", 1) for i, a in enumerate(args) if a == "-c")
            command = [json.loads(config["mcp_servers.guides.command"]),
                       *json.loads(config["mcp_servers.guides.args"])]
            self.root = Path(command[-1]).parent
            if calls is not None:
                messages = [rpc(1, "initialize", protocolVersion="2025-06-18"),
                            dict(jsonrpc="2.0", method="notifications/initialized"),
                            rpc(2, "tools/list"), *calls]
                proc = subprocess.run(command, input="\n".join(map(encode, messages)) + "\n",
                                      capture_output=True, encoding="utf-8", timeout=10, check=True)
                self.responses = [json.loads(line) for line in proc.stdout.splitlines()]
                self.assertEqual(len(self.responses), 2 + len(calls))
                tool, = self.responses[1]["result"]["tools"]
                self.assertEqual(tool["name"], "read_guides")
                self.assertTrue(tool["annotations"]["readOnlyHint"])
                self.assertNotIn("private", encode(tool))
            elif log is not None:
                (self.root / "reads.jsonl").write_text("\n".join(map(encode, log)), encoding="utf-8")
            return "\n".join(map(encode, events))

        with patch("host23._codex_cli", side_effect=cli) as stub:
            result = native24.request(dict(host="codex", effort="high"), "offline", "work", PAGES)
            stub.assert_called_once()
        self.assertFalse(self.root.exists())
        raw, usage, status, diag, reads = result
        host23.validate_diag(diag, status)
        self.assertNotIn("private", encode(diag))
        if status != "ok":
            self.assertEqual((raw, usage, reads), ("", {}, []))
        return result

    def test_same_codex_settings_without_guides_and_strict_tool_rejection(self):
        cfg = dict(host="codex", effort="low")
        with TemporaryDirectory() as directory:
            guided = native24._command(cfg, "m", Path(directory))
        plain = native24._command(cfg, "m", None)
        for _ in range(4):
            index = next(i for i, arg in enumerate(guided) if arg.startswith("mcp_servers.guides."))
            self.assertEqual(guided[index - 1], "-c")
            del guided[index - 1:index + 1]
        self.assertEqual(guided, plain)
        events = [*START, MESSAGE, END]
        with patch("host23._codex_cli", return_value="\n".join(map(encode, events))) as cli:
            self.assertEqual(native24.request(cfg, "m", "work", None)[2], "ok")
            self.assertEqual(cli.call_args.args[0], plain)
        unknown = dict(type="item.completed", item=dict(id="x", type="tool_call", tool="exec"))
        self.assertEqual(self.run_stub([*START, unknown, OPEN, CLOSE, MESSAGE, END])[2], "error")

    def test_usage_errors_keep_specific_diagnostics_with_or_without_guides(self):
        for usage, code in (({"input_tokens": -1}, "usage_invalid"),
                            ({"input_tokens": 1, "cached_input_tokens": 2}, "usage_inconsistent")):
            events = [*START, MESSAGE, dict(END, usage=usage)]
            with patch("host23._codex_cli", return_value="\n".join(map(encode, events))):
                plain = native24.request(dict(host="codex"), "m", "work", None)
            guided = self.run_stub(events, calls=[])
            for result in (plain, guided):
                self.assertEqual((result[2], result[3]["error"]), ("error", code))

    def test_one_read_of_multiple_pages_and_one_terminal_usage(self):
        events = [*START, OPEN, CLOSE, MESSAGE, END]
        raw, usage, status, diag, reads = self.run_stub(events, calls=[invoke_tool(WANTED)])
        self.assertEqual(self.responses[-1]["result"], RESULT)
        self.assertEqual((raw, status, reads), ("answer", "ok", WANTED))
        self.assertEqual((usage["input_tokens"], usage["output_tokens"]), (17, 4))
        self.assertFalse(diag["tool_activity"])
        self.assertEqual(diag["events"]["item.completed"], 1)

    def test_zero_reads_require_an_advertised_tool(self):
        events = [*START, MESSAGE, END]
        result = self.run_stub(events, calls=[])
        self.assertEqual((result[2], result[4]), ("ok", []))
        for journal in (None, (), ([], WANTED), ([], None), ([], [], [])):
            self.assertEqual(self.run_stub(events, journal)[2], "error")

    def test_server_declines_extra_calls_or_arbitrary_arguments(self):
        for invalid in (invoke_tool([]), invoke_tool(["../outside"]), invoke_tool(["state", "state"]),
                        invoke_tool([{}]), rpc(3, "tools/call", name="other", arguments={"pages": WANTED}),
                        rpc(3, "tools/call", name="read_guides", arguments={"pages": WANTED, "path": "x"})):
            result = self.run_stub([*START, MESSAGE, END], calls=[invalid])
            self.assertIn("error", self.responses[-1])
            self.assertEqual(result[2], "error")
        twice = [invoke_tool(WANTED), invoke_tool(["other"])]
        result = self.run_stub([*START, OPEN, CLOSE, MESSAGE, END], calls=twice)
        self.assertIn("error", self.responses[-1])
        self.assertEqual(result[2], "error")

    def test_cli_and_local_read_must_match(self):
        events = [*START, OPEN, CLOSE, MESSAGE, END]
        for log in (([],), ([], WANTED[::-1]), ([], WANTED, ["other"]), ([], ["unavailable"])):
            self.assertEqual(self.run_stub(events, log)[2], "error")
        for change in (dict(tool="shell"), dict(server="other"), dict(status="failed"), dict(id="other"),
                       dict(result={"content": []}), dict(result=dict(RESULT, isError=True)),
                       dict(result=dict(RESULT, structured_content={"other": "private"})),
                       dict(arguments={"pages": WANTED[::-1]}), dict(error="private")):
            forged = deepcopy(events)
            forged[3]["item"].update(change)
            self.assertEqual(self.run_stub(forged)[2], "error")

    def test_forbidden_tools_and_incomplete_or_mixed_turns(self):
        shell = dict(type="item.started", item=dict(id="x", type="command_execution", command="private"))
        for middle in ([OPEN, CLOSE, shell, MESSAGE], [MESSAGE, OPEN, CLOSE], [OPEN, MESSAGE],
                       [dict(OPEN, status="failed"), CLOSE, MESSAGE],
                       [OPEN, CLOSE, OPEN, CLOSE, MESSAGE], [CLOSE, MESSAGE],
                       [OPEN, dict(CLOSE, thread_id="other"), MESSAGE]):
            self.assertEqual(self.run_stub([*START, *middle, END])[2], "error")
        for end in (dict(END, status="incomplete"), dict(END, usage={"input_tokens": -1}),
                    dict(END, turn={"status": "failed"})):
            self.assertEqual(self.run_stub([*START, OPEN, CLOSE, MESSAGE, end])[2], "error")

    def test_matching_text_cannot_override_a_failed_or_malformed_result(self):
        def status(**changes):
            close = dict(CLOSE, item=dict(CLOSE["item"], result=dict(RESULT, **changes)))
            return self.run_stub([*START, OPEN, close, MESSAGE, END])[2]

        for bad in (dict(status="failed"), dict(status="incomplete"), dict(error="private"),
                    dict(incomplete_details="partial"), dict(isError=False, is_error=True)):
            self.assertEqual(status(**bad), "error")
        for field in ("isError", "is_error"):
            for flag in ([], {}, "", 0, 1, True):
                with self.subTest(field=field, flag=flag):
                    self.assertEqual(status(**{field: flag}), "error")
            for flag in (None, False):
                self.assertEqual(status(status="completed", **{field: flag}), "ok")
