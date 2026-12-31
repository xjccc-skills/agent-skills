import base64
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

import model_hosts as hosts
import vision_hosts as vision


IMAGES = (
    base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAAAAAA6fptVAAAACklEQVR4nGNgAAAAAgABSK+kcQAAAABJRU5ErkJggg=="),
    base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAAAAAA6fptVAAAACklEQVR4nGP4DwABAQEAsTj2FAAAAABJRU5ErkJggg=="),
)


class VisionHosts(unittest.TestCase):
    @patch.object(hosts, "_cli")
    @patch.object(hosts, "_ollama")
    def test_bad_arguments_do_not_start_clients(self, api, cli):
        for host, model, digest, images, timeout in (
            ("unknown", "judge", None, IMAGES, 1), ("codex", "--help", None, IMAGES, 1),
            ("codex", "judge", "wrong", IMAGES, 1), ("ollama", "judge", None, IMAGES, 1),
            ("codex", "judge", None, IMAGES[:1], 1), ("ollama", "judge", "digest", (*IMAGES, b"?"), 1),
            ("codex", "judge", None, (b"not a PNG", IMAGES[1]), 1), ("codex", "judge", None, IMAGES, True),
        ):
            with self.subTest(host=host, model=model), self.assertRaises(ValueError):
                vision.request(host, model, digest, "prompt", images, timeout)
        for effort in ("", "--flag", True):
            with self.subTest(effort=effort), self.assertRaises(ValueError):
                vision.request("codex", "judge", None, "prompt", IMAGES, 7, effort)
        with self.assertRaises(ValueError):
            vision.request("ollama", "judge", "digest", "prompt", IMAGES, 7, "medium")
        api.assert_not_called()
        cli.assert_not_called()

    @patch.object(hosts, "_cli")
    def test_codex_only_lists_visible_models_with_declared_text_and_image_input(self, cli):
        item = dict(slug="judge", visibility="list", supported_in_api=True)
        judge = dict(item, input_modalities=["text", "image"])
        entries = [judge, dict(item, slug="unknown"), dict(item, slug="text", input_modalities=["text"]),
                   dict(judge, slug="hidden", visibility="hide"), dict(judge, slug="disabled", supported_in_api=False),
                   dict(item, slug="wrong", input_modalities="text,image")]
        cli.side_effect = ["version\n", json.dumps(dict(models=entries))]
        self.assertEqual(vision.catalog("codex"), ("version", {"judge": None}))
        self.assertEqual([c.args[0] for c in cli.call_args_list],
                         [["codex", "--version"], ["codex", "debug", "models", "--bundled"]])

    @patch.object(subprocess, "run")
    def test_codex_anonymous_attachments_removed_on_success_and_tool_failure(self, run):
        events = [
            dict(type="thread.started", thread_id="temporary"),
            dict(type="item.completed", item=dict(
                id="item_0", type="error", message="Code Mode is unavailable because code-mode host is disabled. "
                "Code mode will fail closed; enable `features.code_mode_host` and install `codex-code-mode-host`.")),
            dict(type="turn.started"),
            dict(type="item.completed", item=dict(id="1", type="agent_message", text="{}")),
            dict(type="turn.completed", usage=dict(input_tokens=12, output_tokens=3)),
        ]
        directories = []

        def invoke(args, **kwargs):
            attachments = [Path(args[i + 1]) for i, arg in enumerate(args) if arg == "--image"]
            self.assertEqual([p.name for p in attachments], ["narrow.png", "wide.png"])
            self.assertEqual(tuple(p.read_bytes() for p in attachments), IMAGES)
            directories.append(attachments[0].parent)
            self.assertEqual(set(directories[-1].iterdir()), set(attachments))
            self.assertFalse(list(Path(kwargs["cwd"]).iterdir()))
            self.assertEqual(kwargs["input"], b"prompt")
            self.assertEqual(kwargs["timeout"], 7)
            for flag in ("--ephemeral", "--ignore-user-config", "read-only", 'web_search="disabled"',
                         "suppress_unstable_features_warning=true"):
                self.assertIn(flag, args)
            self.assertIn("shell_tool=false", " ".join(args))
            return subprocess.CompletedProcess(args, 0, stdout="\n".join(map(json.dumps, events)).encode())

        run.side_effect = invoke
        args = ("codex", "judge", None, "prompt", IMAGES, 7)
        self.assertEqual(vision.request(*args, effort="high"), ("{}", dict(input_tokens=12, output_tokens=3), "ok"))
        self.assertIn('model_reasoning_effort="high"', run.call_args.args[0])
        events.insert(3, dict(type="item.started", item=dict(type="command_execution")))
        with self.assertRaises(hosts._ToolActivity):
            vision.request(*args)
        self.assertNotIn("model_reasoning_effort", " ".join(run.call_args.args[0]))
        self.assertEqual(len(set(directories)), 2)
        self.assertFalse(any(path.exists() for path in directories))


class LocalVision(unittest.TestCase):
    digest = "b" * 64
    tag = dict(name="judge", digest=digest)
    info = dict(model_info={"general.architecture": "test"}, capabilities=["completion", "vision"])
    response = dict(model="judge", done=True, done_reason="stop", eval_count=24, prompt_eval_count=20,
                    message=dict(role="assistant", content="{}"))
    args = ("ollama", "judge", digest, "prompt", IMAGES, 8)

    @patch.object(hosts, "_ollama")
    def test_catalog_excludes_cloud_remote_alias_and_unknown_capabilities(self, api):
        tags = [self.tag, dict(self.tag, name="judge:cloud"), dict(self.tag, name="alias", remote_host="remote"),
                dict(self.tag, name="remote"), dict(self.tag, name="unknown"), dict(self.tag, name="text"),
                dict(self.tag, name="missing"), dict(self.tag, name="embedding")]
        api.side_effect = [dict(version="test"), dict(models=tags), self.info, dict(self.info, remote_model="alias"),
                           {}, dict(self.info, capabilities=["completion"]), dict(self.info, model_info={}),
                           dict(self.info, capabilities=["vision"])]
        self.assertEqual(vision.catalog("ollama"), ("test", {"judge": self.digest}))
        self.assertEqual([call.args[0] for call in api.call_args_list], ["version", "tags"] + ["show"] * 6)

    @patch.object(hosts, "_ollama")
    def test_ollama_one_prompt_with_both_images_and_explicit_truncation(self, api):
        for reason, status in [("stop", "ok"), ("length", "truncated")]:
            api.side_effect = [dict(models=[self.tag]), self.info, dict(self.response, done_reason=reason)]
            self.assertEqual(vision.request(*self.args), ("{}", dict(input_tokens=20, output_tokens=24), status))
            route, body, timeout = api.call_args.args
            self.assertEqual((route, body["format"], timeout), ("chat", "json", 8))
            encoded = [base64.b64encode(data).decode() for data in IMAGES]
            self.assertEqual(body["messages"], [dict(role="user", content="prompt", images=encoded)])
            self.assertFalse(body["stream"])

    @patch.object(hosts, "_ollama")
    def test_weight_or_vision_capability_change_stops_before_chat(self, api):
        for replies in ([dict(models=[dict(self.tag, digest="c" * 64)])],
                        [dict(models=[self.tag]), dict(self.info, remote_host="remote")],
                        [dict(models=[self.tag]), dict(self.info, capabilities=["completion"])]):
            api.side_effect = replies
            with self.assertRaises(hosts._HostChanged):
                vision.request(*self.args)
        self.assertNotIn("chat", [call.args[0] for call in api.call_args_list])

    @patch.object(hosts, "_ollama")
    def test_rejects_tools_malformed_incomplete_and_mismatched_responses(self, api):
        for change in (dict(tool_calls=["tool"]), dict(message=dict(self.response["message"], tool_calls=[1])),
                       dict(eval_count=True), dict(model="other"), dict(done=False), dict(remote_model="remote")):
            api.side_effect = [dict(models=[self.tag]), self.info, dict(self.response, **change)]
            with self.subTest(change=change), self.assertRaises(ValueError):
                vision.request(*self.args)
