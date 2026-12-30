"""Offline transport checks. Real CLI config parsing is an explicit, account-free check."""
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch

import native32
import native31
from paper import encode
from test_transport31 import ANSWER, END, START, VERSION, stream
import transport31

MODEL = "gpt-original"
ENTRY = dict(slug=MODEL, visibility="list", supported_in_api=True, default_reasoning_level="low",
             supported_reasoning_levels=[dict(effort="low"), dict(effort="high")])
LOGIN = subprocess.CompletedProcess([], 0, "", "Logged in using ChatGPT\n")
CLI = subprocess.CompletedProcess([], 0, VERSION + "\n", "")
SAMPLE = stream([*START, ANSWER, END])


def catalog(*models):
    return subprocess.CompletedProcess([], 0, encode(dict(models=models)), "")


def settings(args):
    return [args[i + 1] for i, arg in enumerate(args) if arg == "-c"]


class NativeTests(unittest.TestCase):
    def test_command_keeps_read_only_isolation_and_uses_the_official_route_only(self):
        args = native32.command(MODEL, VERSION)
        self.assertEqual(args[:2], ["codex", "exec"])
        self.assertEqual(args[-1], "-")
        for option in ("--ignore-user-config", "--strict-config", "--ephemeral", "--skip-git-repo-check",
                       "--json", "--model", "--sandbox"):
            self.assertEqual(args.count(option), 1)
        self.assertEqual(args[args.index("--model") + 1], MODEL)
        self.assertEqual(args[args.index("--sandbox") + 1], "read-only")
        config = tomllib.loads("\n".join(settings(args)))
        self.assertEqual(config["model_provider"], "r32_chatgpt")
        self.assertEqual(config["model_providers"], {"r32_chatgpt": dict(
            name="OpenAI", requires_openai_auth=True, base_url="https://chatgpt.com/backend-api/codex",
            wire_api="responses", supports_websockets=False, http_headers=dict(version="0.178.0"),
            request_max_retries=0, stream_max_retries=0)})
        self.assertEqual(config["forced_login_method"], "chatgpt")
        self.assertEqual(config["model_reasoning_effort"], "low")
        self.assertEqual(config["project_doc_max_bytes"], 0)
        self.assertEqual(config["web_search"], "disabled")
        self.assertNotIn("mcp_servers", config)
        self.assertEqual(config["features"], dict(shell_tool=False, multi_agent=False, plugins=False,
                                                  unbounded_connection_retries=False))

    @patch("native32.subprocess.run")
    def test_identity_and_one_turn_share_a_filtered_environment(self, run):
        excluded = {"OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_API_BASE", "OPENAI_FEDERATION_RULE_ID",
                    "OPENAI_IDENTITY_TOKEN_FILE", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN",
                    "CODEX_REFRESH_TOKEN_URL_OVERRIDE", "CODEX_REVOKE_TOKEN_URL_OVERRIDE",
                    "CODEX_APP_SERVER_LOGIN_CLIENT_ID"}
        run.side_effect = [LOGIN, CLI, catalog(ENTRY), LOGIN, CLI,
                           subprocess.CompletedProcess([], 0, SAMPLE, "private-stderr")]
        env = dict.fromkeys(excluded, "private-value")
        env["CODEX_HOME"] = "login-location"
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(native32.select(MODEL), (VERSION, MODEL))
            self.assertTrue(native32.verified(VERSION))
            receipt = native32.request(MODEL, VERSION, "private-prompt")
            self.assertEqual(dict(os.environ), env)
        self.assertEqual(run.call_count, 6)
        for call in run.call_args_list:
            self.assertEqual(call.kwargs["env"], dict(CODEX_HOME="login-location"))
            self.assertFalse(Path(call.kwargs["cwd"]).exists())
        for call in run.call_args_list[:-1]:
            self.assertEqual(call.kwargs["stdin"], subprocess.DEVNULL)
        discovery = tomllib.loads("\n".join(settings(run.call_args_list[2].args[0])))
        self.assertEqual(discovery, dict(model_provider="openai", forced_login_method="chatgpt",
                                         openai_base_url="https://chatgpt.com/backend-api/codex"))
        self.assertEqual(run.call_args.kwargs["input"], "private-prompt")
        self.assertNotIn("private-prompt", run.call_args.args[0])
        self.assertEqual(run.call_args.kwargs["timeout"], 180)
        self.assertEqual(receipt.keys(), {"ns", "failure", "saved"})
        self.assertGreaterEqual(receipt["ns"], 0)
        self.assertEqual(receipt["failure"], "")
        self.assertEqual(receipt["saved"], transport31.capture(SAMPLE, 0, VERSION))
        self.assertEqual(transport31.replay(receipt["saved"], VERSION)["usage"]["input_tokens"], 17)
        self.assertNotIn("private", encode(receipt))

    @patch("native32._metadata")
    def test_only_requested_model_including_matching_catalog_alias(self, metadata):
        alias = dict(ENTRY, slug="codex/" + MODEL)
        unrelated = dict(ENTRY, slug="gpt-other", supported_reasoning_levels=None)
        for items in ([unrelated, alias], [ENTRY, alias], [ENTRY]):
            metadata.side_effect = [LOGIN, CLI, catalog(*items)]
            self.assertEqual(native32.select(MODEL), (VERSION, MODEL))
        for items in ([], [unrelated], [ENTRY, ENTRY], [dict(ENTRY, visibility="hide")],
                      [dict(ENTRY, supported_in_api=1)], [dict(ENTRY, supported_reasoning_levels=None)],
                      [dict(ENTRY, supported_reasoning_levels=[dict(effort="high")])],
                      [dict(ENTRY, supported_reasoning_levels=[dict(effort="low"), {}])],
                      [ENTRY, dict(alias, default_reasoning_level="high")],
                      [ENTRY, dict(alias, supported_reasoning_levels=[dict(effort="low")])]):
            metadata.side_effect = [LOGIN, CLI, catalog(*items)]
            with self.subTest(items=items), self.assertRaises(ValueError):
                native32.select(MODEL)

    @patch("native32.subprocess.run")
    def test_malformed_catalog_never_issues_a_turn(self, run):
        for invalid in ("not JSON", "null", '{"models":null}', '{"models":[],"models":[]}'):
            run.reset_mock()
            run.side_effect = [LOGIN, CLI, subprocess.CompletedProcess([], 0, invalid, "")]
            with self.assertRaises(ValueError):
                native32.select(MODEL)
            self.assertEqual(run.call_count, 3)
            self.assertFalse(any("exec" in call.args[0] for call in run.call_args_list))

    @patch("native32.subprocess.run")
    def test_not_signed_in_or_changed_version_never_verifies(self, run):
        for responses in ([subprocess.CompletedProcess([], 0, "Logged in using ChatGPT-alt", "")],
                          [subprocess.CompletedProcess([], 0, "API key configured", "")],
                          [subprocess.CompletedProcess([], 1, "Logged in using ChatGPT", "")],
                          [LOGIN, subprocess.CompletedProcess([], 0, "codex-cli 0.999.0", "")],
                          [LOGIN, subprocess.CompletedProcess([], 0, "bad-version", "")],
                          [subprocess.TimeoutExpired("codex", 30)], [OSError()]):
            run.side_effect = responses
            self.assertFalse(native32.verified(VERSION))
        self.assertFalse(any("exec" in call.args[0] for call in run.call_args_list))

    @patch("native32.subprocess.run")
    def test_invalid_name_or_version_cannot_override_settings(self, run):
        for name in (None, "", "codex/" + MODEL, "gpt-other\n", "gpt-x --oss", "--model"):
            with self.assertRaises(ValueError):
                native32.select(name)
            with self.assertRaises(ValueError):
                native32.request(name, VERSION, "prompt")
        with self.assertRaises(ValueError):
            native32.request(MODEL, VERSION + '\nmodel_provider="other"', "prompt")
        run.assert_not_called()

    @patch("native32.subprocess.run")
    def test_preserve_failed_receipts_and_never_redeliver(self, run):
        denied = encode(dict(type="turn.failed", error=dict(code="model_access_denied")))
        for outcome, reason in (
            (subprocess.TimeoutExpired("codex", 180, output=stream(START).encode()), "timeout"),
            (subprocess.CompletedProcess([], 1, denied, "private"), "unsupported_or_denied"),
            (subprocess.CompletedProcess([], 1, "", "unexpected argument"), "cli_arguments"),
            (subprocess.CompletedProcess([], 1, "", "read-only file system"), "read_only_filesystem"),
            (OSError("private"), "cli_unavailable"),
        ):
            run.reset_mock()
            run.side_effect = [outcome]
            receipt = native32.request(MODEL, VERSION, "private")
            run.assert_called_once()
            self.assertIn(receipt["failure"], native31.FAILURES)
            self.assertEqual(receipt["failure"], reason)
            self.assertNotIn("private", encode(receipt))
            self.assertEqual(transport31.replay(receipt["saved"], VERSION)["status"], "error")
            if reason == "timeout":
                self.assertEqual(receipt["saved"], transport31.capture(stream(START), -1, VERSION))


def check_cli_configuration():
    """Optional parser check for the installed CLI. No account, catalog or inference command."""
    with TemporaryDirectory(prefix="r32-offline-") as root:
        env = dict(HOME=root, CODEX_HOME=root, PATH=os.environ["PATH"])

        def cli(*args):
            return subprocess.run(["codex", *args], cwd=root, env=env, stdin=subprocess.DEVNULL,
                                  capture_output=True, encoding="utf-8", timeout=10)

        version = cli("--version").stdout.strip()
        args = native32.command(MODEL, version)
        options = [arg for setting in settings(args) for arg in ("-c", setting)]
        result = cli("features", "list", *options)
        retries = [line.split() for line in result.stdout.splitlines()
                   if line.startswith("unbounded_connection_retries ")]
        if result.returncode or len(retries) != 1 or retries[0][-1] != "false":
            raise ValueError("CLI 未接受 R32 配置或仍启用无限重连")
        for invalid, expected in (('model_provider="missing"', "missing"),
                                  ('model_providers.r32_chatgpt.supports_websockets="invalid"', "supports_websockets")):
            bad = cli("features", "list", *options, "-c", invalid)
            if not bad.returncode or expected not in bad.stderr:
                raise ValueError("CLI 未拒绝无效配置")
        print(f"{version} 配置解析通过，两个无效配置均被拒绝。未发题。")


if __name__ == "__main__":
    unittest.main()
