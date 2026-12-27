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
                         [["codex", "--version"], ["codex", "debug", "models"]])

    def setUp(self):
        self.events = [
            dict(type="thread.started", thread_id="fixture"),
            dict(type="turn.started"),
            dict(type="item.completed", item=dict(id="0", type="reasoning", text="private")),
            dict(type="item.started", item=dict(id="1", type="agent_message")),
            dict(type="item.completed", item=dict(id="1", type="agent_message", text="<html>答卷</html>")),
            dict(type="turn.completed", usage=dict(input_tokens=40, output_tokens=15)),
        ]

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
            self.assertIn('model_reasoning_effort="high"', args)
            output = "\n".join(map(json.dumps, self.events))
            return subprocess.CompletedProcess(args, 0, stdout=output.encode())

        run.side_effect = invoke
        answer = hosts.request(dict(config("codex"), effort="high"), "first", "题面")
        self.assertEqual(answer, ("<html>答卷</html>", {"input_tokens": 40, "output_tokens": 15}, "ok"))
        self.assertFalse(Path(run.call_args.kwargs["cwd"]).exists())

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
        with self.assertRaisesRegex(ValueError, "changed"):
            hosts.request(self.settings, "local", "题目")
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
