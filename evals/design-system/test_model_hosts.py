import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import model_hosts as hosts


def config(host, **environment):
    return dict(host=host, effort=None, timeout=17, environment=environment)


class ModelNames(unittest.TestCase):
    @patch.object(hosts, "_cli")
    def test_registry_names_and_unsafe_catalog_or_plan_entries(self, cli):
        name = "registry.example:5000/provider/model-1.2:q4_0"
        self.assertEqual(hosts.validate_model(name), name)
        for invalid in (None, "", "model\n", "--flag", "=formula", "../program", "a/../b"):
            with self.subTest(name=invalid), self.assertRaises(ValueError):
                hosts.request(config("codex"), invalid, "paper")
        cli.assert_not_called()
        item = dict(slug="--flag", visibility="list", supported_in_api=True)
        cli.side_effect = ["fixture", json.dumps(dict(models=[item]))]
        with self.assertRaisesRegex(ValueError, "invalid model name"):
            hosts.catalog("codex")


class CodexHost(unittest.TestCase):
    @patch.object(hosts, "_cli")
    def test_lists_visible_supported_models_without_inference(self, cli):
        def entry(name, visibility="list", supported=True):
            return dict(slug=name, visibility=visibility, supported_in_api=supported)

        items = [entry("first"), entry("second"), entry("hidden", "hide"), entry("disabled", supported=False)]
        cli.side_effect = ["codex-cli fixture\n", json.dumps(dict(models=items))]
        self.assertEqual(hosts.catalog("codex"), ("codex-cli fixture", {"first": None, "second": None}))
        self.assertEqual([call.args[0] for call in cli.call_args_list],
                         [["codex", "--version"], ["codex", "debug", "models", "--bundled"]])

    @patch.object(hosts, "_cli")
    def test_check_only_selected_models_with_declared_levels(self, cli):
        item = dict(visibility="list", supported_in_api=True)
        entries = [dict(item, slug="old"), dict(item, slug="new", supported_reasoning_levels=[{"effort": "medium"}])]
        cli.side_effect = ["fixture", json.dumps({"models": entries})]
        levels = {}
        _, catalog = hosts.catalog("codex", levels=levels)
        hosts.check_effort(catalog, "medium", levels)
        hosts.check_effort(["old"], "high", levels)
        with self.assertRaisesRegex(ValueError, "high.*new"):
            hosts.check_effort(catalog, "high", levels)

    @patch.object(hosts, "_cli")
    def test_auto_effort_uses_each_model_default_without_forcing_a_level(self, cli):
        hosts.check_effort(["a", "b"], "auto", {"a": {"medium"}, "b": {"low"}})
        cli.return_value = "\n".join(map(json.dumps, self.events))
        hosts.request(dict(config("codex"), effort="auto"), "b", "试卷")
        self.assertFalse(any(arg.startswith("model_reasoning_effort=") for arg in cli.call_args.args[0]))

    def setUp(self):
        self.events = [
            dict(type="thread.started", thread_id="fixture"),
            dict(type="turn.started"),
            dict(type="item.completed", item=dict(id="0", type="reasoning", text="private")),
            dict(type="item.started", item=dict(id="1", type="agent_message")),
            dict(type="item.completed", item=dict(id="1", type="agent_message", text="<html>答卷</html>")),
            dict(type="turn.completed", usage=dict(input_tokens=40, output_tokens=15)),
        ]
        self.notice = dict(type="item.completed", item=dict(
            id="item_0", type="error", message="Code Mode is unavailable because code-mode host is disabled. "
            "Code mode will fail closed; enable `features.code_mode_host` and install `codex-code-mode-host`."))

    def test_only_observed_code_mode_notices_can_precede_a_complete_turn(self):
        message = self.notice["item"]["message"]
        for text in (message, message.replace("Code mode will fail closed", "Falling back to direct tools")):
            event = dict(self.notice, item=dict(self.notice["item"], message=text))
            events = [self.events[0], event, *self.events[1:]]
            answer = hosts._codex("\n".join(map(json.dumps, events)))
            self.assertEqual(answer, ("<html>答卷</html>", {"input_tokens": 40, "output_tokens": 15}, "ok"))

    def test_codex_0178_known_notice_with_warning_severity(self):
        def parse(**fields):
            notice = dict(self.notice, item=dict(self.notice["item"], **fields))
            return hosts._codex("\n".join(map(json.dumps, [self.events[0], notice, *self.events[1:]])))

        self.assertEqual(parse(severity="warning"), ("<html>答卷</html>", self.events[-1]["usage"], "ok"))
        for fields in (dict(severity="error"), dict(severity=None), dict(severity="warning", status=429),
                       dict(severity="warning", message="Reconnecting... 1/5")):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                parse(**fields)

    def test_startup_notice_does_not_excuse_other_events_or_incomplete_turns(self):
        start = [self.events[0], self.notice]
        rest = self.events[1:]
        item = self.notice["item"]
        bad = [
            [self.notice, *self.events], [*start, self.notice, *rest], [*start, *rest[1:]],
            [*start, *rest[:-1]], [*start, rest[0], rest[-1]], [*start, *rest, *self.events],
            [*start, rest[0], dict(type="turn.failed"), *rest[1:]],
            [*self.events[:2], self.notice, *self.events[2:]],
            [*start, dict(type="error", message="HTTP 429"), *rest],
            [*start, rest[0], dict(type="error", message="Reconnecting... 1/5"), *rest[1:]],
        ]
        for change in (dict(id=""), dict(id="1"), dict(type="warning"), dict(status=429),
                       dict(message="HTTP 429"), dict(message="Reconnecting... 1/5"),
                       dict(message="Unknown warning"), dict(message=item["message"] + " HTTP 429")):
            bad.append([self.events[0], dict(self.notice, item=dict(item, **change)), *rest])
        for events in bad:
            with self.subTest(events=events), self.assertRaises(ValueError):
                hosts._codex("\n".join(map(json.dumps, events)))
        raw = "\n".join(map(json.dumps, [*start, *rest]))
        with self.assertRaises(ValueError):
            hosts._codex(raw.replace('"type": "error"', '"type": "tool_call", "type": "error"'))

    def test_code_mode_notice_never_disables_tool_checks(self):
        for event in (dict(self.notice, tool_calls=[{"name": "private"}]),
                      dict(self.notice, item=dict(self.notice["item"], function_call={"name": "private"}))):
            with self.assertRaises(hosts._ToolActivity):
                hosts._codex("\n".join(map(json.dumps, [self.events[0], event, *self.events[1:]])))

    @patch.object(subprocess, "run")
    def test_isolated_turn_returns_only_the_final_text(self, run):
        def invoke(args, **kwargs):
            self.assertFalse(list(Path(kwargs["cwd"]).iterdir()))
            self.assertEqual(kwargs["input"], "题面".encode())
            self.assertEqual(kwargs["timeout"], 17)
            self.assertEqual(args[:2], ["codex", "exec"])
            self.assertEqual(args[-1], "-")
            self.assertIn("--ignore-user-config", args)
            self.assertIn("--ephemeral", args)
            self.assertIn("read-only", args)
            self.assertIn('web_search="disabled"', args)
            self.assertIn("suppress_unstable_features_warning=true", args)
            flags = next(arg for arg in args if arg.startswith("features={"))
            for feature in ("shell_tool", "skill_search", "tool_suggest", "multi_agent_v2", "sleep_tool",
                            "code_mode", "code_mode_only", "code_mode_host"):
                self.assertIn(feature + "=false", flags)
            self.assertIn('model_reasoning_effort="high"', args)
            output = "\n".join(map(json.dumps, self.events))
            return subprocess.CompletedProcess(args, 0, stdout=output.encode())

        run.side_effect = invoke
        answer = hosts.request(dict(config("codex"), effort="high"), "first", "题面")
        self.assertEqual(answer, ("<html>答卷</html>", {"input_tokens": 40, "output_tokens": 15}, "ok"))
        self.assertFalse(Path(run.call_args.kwargs["cwd"]).exists())

    def test_optional_usage_keeps_missing_counts_unknown(self):
        for completion in (dict(type="turn.completed"), dict(type="turn.completed", usage=None)):
            events = [*self.events[:-1], completion]
            answer, usage, status = hosts._codex("\n".join(map(json.dumps, events)))
            self.assertEqual((answer, status), ("<html>答卷</html>", "ok"))
            self.assertEqual(usage, {"input_tokens": None, "output_tokens": None})
        with self.assertRaises(ValueError):
            hosts._codex("\n".join(map(json.dumps, [*self.events[:-1], dict(type="turn.completed", usage=[])])))

    @patch.object(hosts, "_cli")
    def test_tool_events_excluded_even_if_followed_by_html(self, cli):
        for item in (dict(type="command_execution"), dict(type="mcp_tool_call"),
                     dict(type="agent_message", tool_calls=[{"name": "private"}]),
                     dict(type="reasoning", function_call={"name": "private"})):
            for stage in ("started", "updated", "completed"):
                event = dict(type="item." + stage, item=dict(item, id="tool"))
                cli.return_value = "\n".join(map(json.dumps, [*self.events[:2], event, *self.events[2:]]))
                with self.subTest(stage=stage, item=item), self.assertRaises(ValueError) as caught:
                    hosts.request(config("codex"), "first", "paper")
                self.assertEqual(hosts.diagnostic(caught.exception), "含工具调用事件，按规则排除")
                cli.assert_called_once()
                cli.reset_mock()

    def test_protocol_and_incomplete_errors_do_not_claim_tool_activity(self):
        unknown = dict(type="item.completed", item=dict(id="x", type="private"))
        cases = [
            ([*self.events[:2], unknown, *self.events[2:]], "回执格式或校验异常"),
            (self.events[:-1], "未收到完整答卷"),
            (self.events[:4] + self.events[-1:], "未收到完整答卷"),
            (self.events[:2] + self.events[-1:], "未收到完整答卷"),
        ]
        for events, expected in cases:
            with self.subTest(events=events), self.assertRaises(ValueError) as caught:
                hosts._codex("\n".join(map(json.dumps, events)))
            self.assertEqual(hosts.diagnostic(caught.exception), expected)

    def test_tool_signal_survives_a_failed_turn_or_an_unexpected_envelope(self):
        command = dict(type="item.started", item=dict(id="cmd", type="command_execution"))
        completion = dict(self.events[-1], tool_calls=[{"name": "private"}])
        for events in (self.events[:2] + [command, dict(type="turn.failed")],
                       self.events[:-1] + [completion]):
            with self.assertRaises(ValueError) as caught:
                hosts._codex("\n".join(map(json.dumps, events)))
            self.assertEqual(hosts.diagnostic(caught.exception), "含工具调用事件，按规则排除")

    def test_diagnostics_are_fixed_and_do_not_include_transcript_or_paths(self):
        cases = [
            (OSError("private"), "本机服务或文件不可用"),
            (RuntimeError("private"), "客户端或服务运行失败"),
            (TimeoutError("private"), "客户端请求超时"),
            (subprocess.TimeoutExpired(["private"], 1), "客户端请求超时"),
            (ValueError("private"), "回执格式或校验异常"),
            (Exception("private"), "未识别的客户端错误"),
        ]
        for exc, expected in cases:
            self.assertEqual(hosts.diagnostic(exc), expected)

    @patch.object(hosts, "_cli")
    def test_rejects_multiple_turns_tools_and_unfinished_items(self, cli):
        tool = dict(type="item.completed", item=dict(id="2", type="command_execution"))
        for events in (self.events * 2, self.events[:-1], self.events[:4] + self.events[-1:],
                       self.events[:-1] + [tool, self.events[-1]], self.events[:4] + self.events[2:]):
            with self.subTest(events=events), self.assertRaises(ValueError):
                cli.return_value = "\n".join(map(json.dumps, events))
                hosts.request(config("codex"), "first", "paper")

    @patch.object(subprocess, "run")
    def test_redacts_client_failures(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, stdout=b"secret", stderr=b"secret")
        with self.assertRaisesRegex(RuntimeError, "^model client exit 1$"):
            hosts.request(config("codex"), "first", "secret")
        run.side_effect = subprocess.TimeoutExpired(["secret"], 17)
        with self.assertRaisesRegex(TimeoutError, "^model client timed out$"):
            hosts.request(config("codex"), "first", "secret")


class OllamaHost(unittest.TestCase):
    digest = "a" * 64
    settings = config("ollama", digests={"local": digest})
    tag = dict(name="local", digest=digest)
    reply = dict(model="local", done=True, done_reason="stop", prompt_eval_count=0, eval_count=30,
                 message=dict(role="assistant", content="答卷"))

    @patch.object(hosts, "_ollama")
    def test_tool_activity_counts_as_missing_with_same_reason_as_codex(self, api):
        message = dict(self.reply["message"], tool_calls=[{"name": "private"}])
        api.side_effect = [dict(models=[self.tag]), dict(self.reply, message=message)]
        with self.assertRaises(ValueError) as caught:
            hosts.request(self.settings, "local", "paper")
        self.assertEqual(hosts.diagnostic(caught.exception), "含工具调用事件，按规则排除")
        self.assertEqual(api.call_count, 2)

    @patch.object(hosts, "_ollama")
    def test_lists_only_verified_local_completion_models(self, api):
        tags = [self.tag, dict(self.tag, name="unknown", digest="bad"), dict(self.tag, name="x:cloud"),
                dict(self.tag, name="alias", remote_host="elsewhere"), dict(self.tag, name="embedding"),
                dict(self.tag, name="remote"), dict(self.tag, name="empty")]
        local = dict(model_info={"general.architecture": "fixture"}, capabilities=["completion"])
        api.side_effect = [dict(version="fixture"), dict(models=tags), local,
                           dict(local, capabilities=["embedding"]), dict(local, remote_model="other"), {}]
        self.assertEqual(hosts.catalog("ollama"), ("fixture", {"local": self.digest}))
        self.assertEqual([call.args[0] for call in api.call_args_list],
                         ["version", "tags", "show", "show", "show", "show"])

    @patch.object(hosts, "_ollama")
    def test_rechecks_digest_before_each_paper_and_marks_truncation(self, api):
        tags = dict(models=[self.tag])
        api.side_effect = [tags, self.reply, tags, dict(self.reply, done_reason="length"),
                           dict(models=[dict(self.tag, digest="b" * 64)])]
        answer = hosts.request(self.settings, "local", "题目")
        self.assertEqual(answer, ("答卷", {"input_tokens": 0, "output_tokens": 30}, "ok"))
        _, body, timeout = api.call_args.args
        self.assertEqual(timeout, 17)
        self.assertEqual(body["messages"], [dict(role="user", content="题目")])
        self.assertGreaterEqual(body["options"]["num_predict"], 8192)
        self.assertEqual(hosts.request(self.settings, "local", "题目")[2], "truncated")
        with self.assertRaisesRegex(ValueError, "changed") as caught:
            hosts.request(self.settings, "local", "题目")
        self.assertEqual(hosts.diagnostic(caught.exception), "本机模型或适配程序已变更")
        self.assertEqual([call.args[0] for call in api.call_args_list], ["tags", "chat", "tags", "chat", "tags"])

    @patch.object(hosts, "_ollama")
    def test_rejects_remote_alias_and_wrong_or_invalid_responses(self, api):
        api.return_value = dict(models=[dict(self.tag, remote_model="other")])
        with self.assertRaisesRegex(ValueError, "changed"):
            hosts.request(self.settings, "local", "paper")
        api.assert_called_once()
        for change in (dict(model="other"), dict(done=False), dict(done_reason="error"),
                       dict(eval_count=-1), dict(eval_count=True), dict(prompt_eval_count=0.5)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                api.side_effect = [dict(models=[self.tag]), dict(self.reply, **change)]
                hosts.request(self.settings, "local", "paper")

    @patch("http.client.HTTPConnection")
    def test_loopback_client_stops_at_redirect(self, connection):
        client = connection.return_value
        client.getresponse.return_value.__enter__.return_value.status = 307
        with self.assertRaisesRegex(RuntimeError, "307"):
            hosts.catalog("ollama")
        connection.assert_called_once_with("127.0.0.1", 11434, timeout=30)
        client.request.assert_called_once()


class CommandHost(unittest.TestCase):
    def test_trusted_program_reads_stdin_in_empty_directory_and_is_pinned(self):
        with tempfile.TemporaryDirectory() as directory:
            program = Path(directory) / "test adapter"
            program.write_text("""#!/usr/bin/env python3
import os, sys
assert not os.listdir()
assert sys.argv[1:] == ["fixture"]
sys.stdout.buffer.write(sys.stdin.buffer.read())
""", encoding="utf-8")
            program.chmod(0o700)
            settings = config("command", program=str(program), sha256=hashlib.sha256(program.read_bytes()).hexdigest())
            text = "离线\r\n内容\n"
            result = hosts.request(settings, "fixture", text)
            self.assertEqual(result, (text, {"input_tokens": None, "output_tokens": None}, "ok"))
            program.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "adapter changed"):
                hosts.request(settings, "fixture", text)

    @patch.object(hosts, "_cli")
    def test_rejects_bad_config_without_starting_any_model(self, cli):
        for settings in (config("unknown"), config("command", program="relative"),
                         dict(config("codex"), timeout=False), dict(config("codex"), timeout=0)):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                hosts.request(settings, "fixture", "paper")
        cli.assert_not_called()
