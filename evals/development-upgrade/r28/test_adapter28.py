"""Native discovery and timeout replay, entirely independent of account and network."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import os
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import adapter28
import host23
from materials24 import Paper
from paper import encode
import r28
import receipts26
import transport28


def options(**extra):
    defaults = dict(host="codex", program=None, models=["m"], all=False, effort="low")
    return SimpleNamespace(**(defaults | extra))


class CatalogTests(unittest.TestCase):
    def test_user_catalog_differs_from_isolated_execution(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, {"CODEX_HOME": tmp}):
            (Path(tmp) / "config.toml").write_text('model_provider="custom"', encoding="utf-8")

            def cli(args, *, env, cwd, **kwargs):
                self.assertEqual(env["CODEX_HOME"], cwd)
                self.assertFalse((Path(cwd) / "config.toml").exists())
                if args == ["codex", "--version"]:
                    return CompletedProcess(args, 0, "codex-cli 0.178.0\n")
                self.assertEqual(args, ["codex", "debug", "models", "--bundled", "-c", 'model_provider="openai"'])
                slug = "custom/m" if env["CODEX_HOME"] == tmp else "m"
                model = dict(slug=slug, visibility="list", supported_in_api=True,
                             supported_reasoning_levels=[dict(effort="low")])
                return CompletedProcess(args, 0, encode(dict(models=[model, dict(model, slug="x", visibility="hide"),
                                                                     dict(model, slug="y", supported_in_api=False)])))

            with patch("subprocess.run", side_effect=cli):
                self.assertEqual(adapter28.catalog("codex"), (VERSION, {"m": dict(supported=["low"], default=None)}))
                names, env = adapter28.select(options(all=True, models=None))
                self.assertEqual(names, ["m"])
                self.assertEqual(env["selection"], "all")
                self.assertNotIn("custom", encode(env))
                with self.assertRaisesRegex(ValueError, "isolated"):
                    adapter28.select(options(models=["custom/m"]))
            self.assertEqual(os.environ["CODEX_HOME"], tmp)

    def test_preflight_checks_every_model_and_pins_capabilities(self):
        levels = {"m": dict(supported=["low"]), "other": dict(supported=["high"])}
        with patch("adapter28.catalog", return_value=("v1", levels)):
            for args in (options(all=True), options(models=["m", "other"]), options(models=["m", "missing"]),
                         options(models=["m", "m"]), options(effort="unlisted"), options(program="custom")):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    adapter28.select(args)
            frozen = adapter28.select(options())
            self.assertEqual(adapter28.select(options(all=True, effort=None))[0], ["m", "other"])
            levels["m"]["supported"].append("high")
            self.assertNotEqual(frozen, adapter28.select(options()))

    def test_reject_ambiguous_or_unavailable_catalog_without_fallback(self):
        model = dict(slug="m", visibility="list", supported_in_api=True)
        for items in ([], [model, model], [dict(model, slug="x\ny")], [dict(model, supported_in_api=1)],
                      [dict(model, supported_reasoning_levels="low")], [dict(model, supported_reasoning_levels=[1])]):
            with patch("adapter28._metadata", side_effect=[encode(dict(models=items)), "v1"]):
                with self.assertRaises(ValueError):
                    adapter28.catalog("codex")
        with patch("subprocess.run", return_value=CompletedProcess([], 2, "")) as cli:
            with self.assertRaisesRegex(ValueError, "catalog unavailable"):
                adapter28.catalog("codex")
            cli.assert_called_once()

    def test_cli_budget_run_and_resume_share_the_isolated_selection(self):
        model = dict(slug="m", visibility="list", supported_in_api=True, default_reasoning_level="low",
                     supported_reasoning_levels=[dict(effort="low"), dict(effort="high")])
        visible = [model]

        def metadata(args, root):
            return VERSION if args == ["--version"] else encode(dict(models=visible))

        with (TemporaryDirectory() as tmp, patch("adapter28._metadata", side_effect=metadata),
              patch("r28.dispatch", return_value=0) as dispatch, redirect_stdout(StringIO()) as output):
            self.assertEqual(r28.main(["list", "--host", "codex"]), 0)
            self.assertEqual(output.getvalue().strip(), "m")
            folder = Path(tmp) / "batch"
            common = ["--host", "codex", "--all", "--tasks", "next-simple1", "--effort", "low"]
            resume = ["resume", "--host", "codex", "--out", str(folder)]
            self.assertEqual(r28.main(["budget", *common]), 0)
            with self.assertRaisesRegex(ValueError, "isolated"):
                r28.main(["run", "--host", "codex", "--out", str(folder), "--models", "custom/m"])
            self.assertFalse(folder.exists())
            dispatch.assert_not_called()
            self.assertEqual(r28.main(["run", *common, "--out", str(folder)]), 0)
            self.assertEqual(r28.main(resume), 0)
            dispatch.assert_called_with(folder, 1, resume=True)
            model["default_reasoning_level"] = "high"
            with self.assertRaisesRegex(ValueError, "changed"):
                r28.main(resume)
            model["default_reasoning_level"] = "low"
            visible.append(dict(model, slug="added"))
            with self.assertRaisesRegex(ValueError, "changed"):
                r28.main(resume)
            self.assertEqual(dispatch.call_count, 2)
            self.assertFalse(list((folder / "issued").iterdir()))

    def test_ollama_and_command_keep_the_original_selectors(self):
        with patch("hosts.catalog", return_value=("v", {"m": "x"})):
            self.assertEqual(adapter28.select(options(host="ollama", effort=None)),
                             (["m"], dict(version="v", digests={"m": "x"})))
        with self.assertRaisesRegex(ValueError, "command requires"):
            adapter28.select(options(host="command", effort=None))


# Local loopback CLI timeout trace with only the thread ID replaced.
# The second variant adds the severity field reported by the R27 reviewer.
LEGACY = "codex-cli 0.172.0-alpha.2"
VERSION = "codex-cli 0.178.0"
TRACE = [
    {"type": "thread.started", "thread_id": "offline"},
    {"type": "turn.started"},
    {"type": "error", "message": "Reconnecting... 2/5 (request timed out)"},
    {"type": "error", "message": "Reconnecting... 3/5 (request timed out)"},
    {"type": "error", "message": "Reconnecting... 4/5 (request timed out)"},
    {"type": "error", "message": "Reconnecting... 5/5 (request timed out)"},
    {"type": "item.completed", "item": {"type": "error", "id": "item_0",
                                      "message": "Falling back from WebSockets to HTTPS transport. request timed out"}},
    {"type": "item.completed", "item": {"id": "item_1", "type": "agent_message", "text": "OK"}},
    {"type": "turn.completed", "usage": {"input_tokens": 17, "cached_input_tokens": 0, "cache_write_input_tokens": 0,
                                       "output_tokens": 1, "reasoning_output_tokens": 0}},
]


def review_trace():
    events = deepcopy(TRACE)
    events[6]["item"]["severity"] = "warning"
    events[-1]["usage"].update(input_tokens=14186, output_tokens=5)
    return events


def config(version=VERSION):
    return dict(host="codex", models=["m"], effort="low",
                environment=dict(version=version, provider='model_provider="openai"'))


def stream(events):
    return "\n".join(map(encode, events))


class TransportTests(unittest.TestCase):
    def replay(self, events, version=VERSION):
        with patch("host23._codex_cli", return_value=stream(events)) as cli:
            result = transport28.request(config(version), "m", "text", None)
            args = cli.call_args.args[0]
            self.assertEqual(args.count('model_provider="openai"'), 1)
            self.assertIn("--ignore-user-config", args)
            self.assertIn("--ephemeral", args)
            self.assertEqual(args[-1], "-")
            self.assertIn('model_reasoning_effort="low"', args)
        host23.validate_diag(result[3], result[2])
        return result

    def test_replay_two_precise_variants_preserves_totals(self):
        for events, version, usage in ((TRACE, LEGACY, (17, 1)), (review_trace(), VERSION, (14186, 5))):
            with self.assertRaisesRegex(host23.Rejected, "turn_event"):
                host23._codex(stream(events), host23.diagnostics("incomplete"))
            raw, counts, status, diag, keys = self.replay(events, version)
            self.assertEqual((raw, status, keys), ("OK", "ok", []))
            self.assertEqual((counts["input_tokens"], counts["output_tokens"]), usage)
            self.assertEqual((diag["reconnects"], diag["events"]["error"], diag["events"]["item.completed"]),
                             (4, 4, 2))
        self.assertEqual(self.replay(TRACE)[2], "error")

    def test_only_recognized_contiguous_retries_and_warning(self):
        events = review_trace()
        for n, patch_item in ((2, {"message": "Reconnecting... 2/5 (unknown)"}), (3, {"error": "unexpected"}),
                              (6, {"severity": "error"}), (6, {"message": "unrelated warning"}),
                              (6, {"id": "item_1"}), (6, {"error": "unexpected"}), (6, {"type": "agent_message"}),
                              (7, {"text": ""}), (8, {"status": "incomplete"}), (8, {"usage": {}}),
                              (8, {"usage": {"input_tokens": 2, "output_tokens": 1, "cached_input_tokens": 3}})):
            altered = deepcopy(events)
            altered[n].get("item", altered[n]).update(patch_item)
            with self.subTest(n=n, fields=patch_item):
                self.assertEqual(self.replay(altered)[:3], ("", {}, "error"))
        extra = dict(type="error", message="Reconnecting... 1/5")
        tool = dict(type="item.started", item=dict(type="command_execution", id="tool"))
        for altered in (events[:3] + events[4:], events[:4] + events[3:], events[:6] + events[7:],
                        events[:7] + events[6:], events[:7] + [extra] + events[7:], events[:-1],
                        events[:7] + [tool] + events[7:], events + events, events[:7] + events[-1:],
                        events[:-1] + [dict(events[-1], thread_id="other")]):
            self.assertEqual(self.replay(altered)[:3], ("", {}, "error"))
        with patch("subprocess.run", return_value=CompletedProcess([], 1, stream(events))):
            self.assertEqual(transport28.request(config(), "m", "text", None)[:3], ("", {}, "error"))

    def test_native_tool_requires_both_journal_and_matching_events(self):
        events = review_trace()
        item = dict(type="mcp_tool_call", server="guides", id="call", tool="read_guides",
                    arguments={"pages": ["state"]})
        opened = dict(type="item.started", item=item)
        result = dict(content=[dict(type="text", text="[state]\nbody")])
        closed = dict(type="item.completed", item=dict(item, result=result))
        with_tool = [*events[:7], opened, closed, *events[7:]]
        pages = {"state": "body"}
        with (patch("host23._codex_cli", return_value=stream(with_tool)),
              patch("native24._journal", return_value=["state"])):
            self.assertEqual(transport28.request(config(), "m", "text", pages)[2::2], ("ok", ["state"]))
            self.assertEqual(transport28.request(config(), "m", "text", {"state": "changed"})[2], "error")
        with patch("host23._codex_cli", return_value=stream(with_tool)), patch("native24._journal", return_value=[]):
            self.assertEqual(transport28.request(config(), "m", "text", pages)[2], "error")
        self.assertEqual(self.replay(with_tool)[2], "error")

    def test_recovered_attempt_replays_without_resending(self):
        row = dict(model="m", id="sample", arm="C")
        plan = dict(config=config(), trials=[row], fingerprint="test")
        paper = Paper("text", (), (), 0, False)
        with TemporaryDirectory() as tmp, patch("host23._codex_cli", return_value=stream(review_trace())) as cli:
            root = Path(tmp)
            for folder in ("issued", "receipts", "answers"):
                (root / folder).mkdir()
            (root / "issued" / row["id"]).touch()
            reply, keys = adapter28.record(root, plan, None, row, "first", paper)
            self.assertEqual(reply.tokens, 14191)
            replay = receipts26.Replay(root, plan, None)
            self.assertEqual(replay.read(row, "first", paper), (reply, keys))
            replay.done()
            with self.assertRaisesRegex(ValueError, "duplicate"):
                adapter28.record(root, plan, None, row, "first", paper)
            cli.assert_called_once()


if __name__ == "__main__":
    unittest.main()
