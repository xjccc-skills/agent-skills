"""Offline native Ollama conversations and receipt compatibility."""
import unittest
from unittest.mock import patch

import ollama24
from materials23 import Paper
from paper import digest, encode
from records23 import parse


CONFIG = dict(host="ollama", max_output=120, environment={"digests": {"local": "a" * 64}})
TAGS = dict(models=[dict(name="local", digest="a" * 64)])
PAGES = {"state": "state body", "limits": "limits body", "handoff": "unrequested body"}


def tool(*keys):
    return dict(function=dict(index=0, name="read_guides", arguments={"pages": list(keys)}))


def response(*calls, content="", **kwargs):
    result = dict(model="local", done=True, done_reason="stop", prompt_eval_count=50, eval_count=20,
                  message=dict(role="assistant", content=content))
    if calls:
        result["message"]["tool_calls"] = list(calls)
    result.update(kwargs)
    return result


class LocalTools(unittest.TestCase):
    def request(self, responses, config=CONFIG, pages=PAGES):
        with patch("hosts.api", side_effect=responses) as api:
            result = ollama24.request(config, "local", "prompt", pages)
        self.assertEqual(api.call_count, len(responses))
        raw, usage, status, diag, reads = result
        paper = Paper("prompt", (), 0)
        row = dict(id="test", model="local")
        data = dict(trial="test", model="local", phase="first", plan="study",
                    paper=paper.metadata(), ns=5, raw=raw, usage=usage, status=status, diag=diag)
        envelope = dict(record=data, sha256=digest(encode(data).encode()))
        parsed = parse(envelope, dict(config=config, fingerprint="study"), row, "first", paper)
        self.assertEqual(parsed.status, status)
        self.assertNotIn("private", encode(diag))
        self.chats = [c.args[1] for c in api.call_args_list if c.args[0] == "chat"]
        return result

    def test_no_read_needs_only_one_call(self):
        for pages in (PAGES, {}):
            result = self.request([TAGS, response(content="done")], pages=pages)
            raw, usage, status, _, reads = result
            self.assertEqual((raw, status, reads), ("done", "ok", []))
            self.assertEqual(usage["input_tokens"], 50)
            self.assertEqual("tools" in self.chats[0], bool(pages))
            self.assertNotIn("state body", encode(self.chats[0]))

    def test_one_tool_many_guides_shared_history_budget_and_counts(self):
        call = dict(tool("limits", "state"), id="call0", type="function")
        first = response(call)
        first["message"]["thinking"] = "private reasoning"
        final = response(content="done", prompt_eval_count=110, eval_count=90)
        raw, usage, status, diag, reads = self.request([TAGS, first, TAGS, final])
        self.assertEqual((raw, status, reads), ("done", "ok", ["limits", "state"]))
        self.assertEqual((usage["input_tokens"], usage["output_tokens"]), (160, 110))
        a, b = self.chats
        self.assertEqual(a["options"], dict(num_predict=120, temperature=0, num_ctx=16384))
        self.assertEqual(b["options"]["num_predict"], 100)
        self.assertEqual(a["tools"][0]["function"]["name"], "read_guides")
        self.assertEqual(a["messages"], [dict(role="user", content="prompt")])
        self.assertNotIn("state body", encode(a))
        self.assertNotIn("tools", b)
        self.assertEqual(b["messages"][:2], [*a["messages"], first["message"]])
        item = b["messages"][-1]
        self.assertEqual((item["role"], item["tool_name"], item["tool_call_id"]), ("tool", "read_guides", "call0"))
        self.assertEqual(item["content"], "[limits]\nlimits body\n\n[state]\nstate body")
        self.assertIn("limits body", item["content"])
        self.assertNotIn("unrequested body", encode(b))
        self.assertNotIn("private", encode((raw, usage, diag, reads)))

    def test_disallowed_calls_are_never_executed(self):
        bad = [
            (tool(),), (tool("../unknown"),), (tool("state", "state"),), (tool(1),),
            (tool("state"), tool("limits")), ({"function": {"name": "other"}},),
            ({"function": {"name": "read_guides", "arguments": '{"pages":["state"]}'}},),
            (dict(tool("state"), unexpected={}),),
            ({"function": {"name": "read_guides", "arguments": {"pages": ["state"], "other": 1}}},),
        ]
        for calls in bad:
            with self.subTest(calls=calls):
                raw, usage, status, diag, reads = self.request([TAGS, response(*calls)])
                self.assertEqual((raw, usage, status, reads), ("", {}, "error", []))
                self.assertTrue(diag["tool_activity"])
        loop = response(tool("state"))
        raw, usage, status, diag, reads = self.request([TAGS, loop, TAGS, response(tool("limits"))])
        self.assertEqual((status, reads, diag["error"]), ("error", ["state"], "item_or_tool"))

    def test_no_silent_fallback_when_unsupported_or_weights_change(self):
        first = response(tool("state"))
        for model in [dict(name="local", digest="b" * 64), dict(TAGS["models"][0], remote_host="private")]:
            result = self.request([TAGS, first, dict(models=[model])])
            self.assertEqual((result[3]["error"], result[4]), ("weights_changed", []))
        for broken in [ValueError("private"), response(model="remote"), response(done=False), response(status="failed"),
                       response(message=dict(role="assistant", content="private", status="incomplete")),
                       response(message=dict(role="tool", content="private")), response(eval_count=True)]:
            result = self.request([TAGS, broken])
            self.assertEqual(result[:3], ("", {}, "error"))
        result = self.request([TAGS, first, TAGS, OSError("private")])
        self.assertEqual((result[2], result[4]), ("error", ["state"]))

    def test_limits_unknown_usage_and_truncation(self):
        first = response(tool("state"))
        for wrong in [True, 0, 1.0, 16384]:
            result = self.request([], config=dict(CONFIG, max_output=wrong))
            self.assertEqual(result[3]["error"], "budget_invalid")
        result = self.request([TAGS, dict(first, eval_count=None)])
        self.assertEqual(result[3]["error"], "usage_incomplete")
        for last in (dict(first, eval_count=120), dict(first, done_reason="length")):
            result = self.request([TAGS, last])
            self.assertEqual((result[2], result[4]), ("truncated", []))
        result = self.request([TAGS, first, TAGS, response(eval_count=101)])
        self.assertEqual(result[3]["error"], "budget_invalid")
        result = self.request([TAGS, first, TAGS, response(prompt_eval_count=None, done_reason="length")])
        self.assertEqual((result[2], result[1]["output_tokens"]), ("truncated", 40))
        self.assertIsNone(result[1]["input_tokens"])
