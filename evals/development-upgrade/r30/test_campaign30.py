"""Exercise real receipts, interrupted requests and publication races without inference."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from threading import Barrier
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import bootstrap30
import adapter30
import campaign30 as campaign
import materials29
import records23
from test_runner28 import answer, config, replied


class Campaign(TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "study"
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.verify = self.enterContext(patch("adapter30.verify"))
        self.record = self.enterContext(patch("guard30.record", side_effect=self.response))
        self.enterContext(patch.object(campaign.m, "stages", side_effect=lambda run: run["stages"]))

        self.calls = []
        self.effects = {}

    def create(self, models=("one",), stages=("check",)):
        common = dict(config(tasks=["next-simple2", "next-repo2", "edge-money2"]),
                      reader="local", mode="fixed", guarded=False, quick=False, models=list(models))
        run = dict(stages=[dict(common, stage=name) for name in stages])
        campaign.create(self.out, run)

    def dispatch(self):
        with records23.dispatch_lock(self.out):
            campaign.progress(self.out)
            return campaign.collect(self.out, campaign.index_for(self.out), dispatch=True)

    def response(self, folder, plan, book, row, phase, paper):
        call = row["model"], row["task"], phase
        self.calls.append(call)
        effect = self.effects.get(call, replied(answer(row["task"])))
        if isinstance(effect, BaseException):
            raise effect
        with patch("host23.request", return_value=effect):
            return records23.record(folder, plan, row, phase, paper), []

    def test_outage_does_not_issue_or_seal_then_recovers(self):
        self.create()
        self.verify.side_effect = ConnectionRefusedError
        with self.assertRaises(ConnectionRefusedError):
            self.dispatch()
        self.record.assert_not_called()
        for name in ("issued", "receipts"):
            self.assertFalse(list((self.out / "check" / name).iterdir()))
        self.assertFalse(list(self.out.rglob("manifest.json")))
        self.verify.side_effect = None
        self.dispatch()
        self.assertEqual(len(self.calls), 3)

    def test_unavailable_model_is_isolated_across_stages(self):
        self.create(("one", "two"), ("check", "main"))

        def changed(cfg, model):
            if model == "one":
                raise adapter30.Unavailable("changed weight")

        self.verify.side_effect = changed
        with self.assertRaisesRegex(ValueError, "unavailable models"):
            self.dispatch()
        # Three public checks and three fixed-mode tasks across five arms.
        self.assertEqual([model for model, *_ in self.calls], ["two"] * 18)
        self.assertFalse(list(self.out.rglob("manifest.json")))
        self.verify.side_effect = None
        self.dispatch()
        self.assertEqual([model for model, *_ in self.calls], ["two"] * 18 + ["one"] * 18)

    def test_change_before_retry_only_resumes_the_earned_retry(self):
        self.create()
        self.effects["one", "next-simple2", "first"] = replied("{")
        self.verify.side_effect = [None, ValueError("version changed")]
        with self.assertRaisesRegex(ValueError, "version changed"):
            self.dispatch()
        self.assertEqual(len(self.calls), 1)
        self.verify.side_effect = None
        self.dispatch()
        self.assertIn("retry_unissued=1 first_unknown=0 retry_unknown=0", self.log.getvalue())
        self.assertEqual([phase for _, _, phase in self.calls], ["first", "retry", "first", "first"])

    def test_inconsistent_retry_markers_cannot_trigger_new_requests(self):
        self.create()
        self.effects["one", "next-simple2", "first"] = replied("{")
        self.verify.side_effect = [None, None, ConnectionRefusedError()]
        with self.assertRaises(ConnectionRefusedError):
            self.dispatch()
        marker, = (self.out / "check" / "issued").iterdir()
        self.assertEqual(marker.read_bytes(), b"retry\n")
        marker.write_bytes(b"")
        self.verify.side_effect = None
        with self.assertRaisesRegex(ValueError, "retry dispatch"):
            self.dispatch()
        self.assertEqual(len(self.calls), 2)

    def test_ambiguous_first_and_retry_never_resent(self):
        self.create()
        self.effects["one", "next-simple2", "first"] = replied("{")
        self.effects["one", "next-simple2", "retry"] = KeyboardInterrupt()
        self.effects["one", "next-repo2", "first"] = KeyboardInterrupt()
        for _ in range(2):
            with self.assertRaises(KeyboardInterrupt):
                self.dispatch()
        _, rows, _ = self.dispatch()["check"]
        self.assertEqual(len(set(self.calls)), len(self.calls))
        self.assertEqual([r["status"] for r in rows], ["missing", "missing", "ok"])
        self.assertEqual((rows[0]["retry_unknown"], rows[1]["first_unknown"]), (1, 1))

    def test_host_failure_with_receipt_pauses_and_keeps_measured_state(self):
        self.create()
        self.effects["one", "next-simple2", "first"] = replied("", 0, "error")
        with self.assertRaisesRegex(ValueError, "host failed"):
            self.dispatch()
        self.assertEqual(len(self.calls), 1)
        self.assertFalse(list(self.out.rglob("manifest.json")))
        _, rows, _ = self.dispatch()["check"]
        self.assertEqual(len(self.calls), 3)
        self.assertEqual([r["status"] for r in rows], ["error", "ok", "ok"])

    def test_locked_dispatch_and_tampered_future_paper_are_rejected(self):
        self.create(stages=("check", "main"))
        with records23.dispatch_lock(self.out), self.assertRaisesRegex(ValueError, "lock"):
            self.dispatch()
        next((self.out / "main" / "papers").glob("*.md")).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "changed blind paper"):
            self.dispatch()
        self.record.assert_not_called()

    def test_failed_or_incomplete_archive_can_be_retried_and_replayed(self):
        self.create()
        batches = self.dispatch()
        target = self.out.with_suffix(".zip")
        original = ZipFile.write

        def interrupted(archive, path, name):
            if name == "manifest.json":
                raise OSError("interrupted")
            original(archive, path, name)

        with patch.object(ZipFile, "write", interrupted), self.assertRaises(OSError):
            campaign.pack(self.out, batches)
        self.assertFalse(target.exists())
        with patch.object(ZipFile, "write"), self.assertRaisesRegex(ValueError, "verification failed"):
            campaign.pack(self.out, batches)
        self.assertEqual(list(self.out.parent.iterdir()), [self.out])
        campaign.pack(self.out, batches)
        if os.name == "posix":
            self.assertEqual(target.stat().st_mode & 0o077, 0)
        restored = self.out.parent / "restored"
        with ZipFile(target) as archive:
            archive.extractall(restored)
        root = records23.load(self.out / "manifest.json")["root"]
        self.assertEqual(campaign.collect(restored, campaign.index_for(restored), expected=root), batches)

    def test_two_packers_publish_exactly_once_and_preserve_the_winner(self):
        self.create()
        batches = self.dispatch()
        target = self.out.with_suffix(".zip")
        rendezvous = Barrier(2, timeout=10)
        link = os.link

        def compete(source, destination):
            rendezvous.wait()
            link(source, destination)

        with patch("os.link", compete), ThreadPoolExecutor(max_workers=2) as pool:
            jobs = [pool.submit(campaign.pack, self.out, batches) for _ in range(2)]
            results = [job.exception() for job in jobs]
        self.assertEqual(results.count(None), 1)
        self.assertEqual(sum(isinstance(r, FileExistsError) for r in results), 1)
        winner = target.read_bytes()
        with self.assertRaises(FileExistsError):
            campaign.pack(self.out, batches)
        self.assertEqual(target.read_bytes(), winner)


class NativeCampaign(TestCase):
    def test_offline_after_catalog_leaves_all_legacy_papers_unissued(self):
        out = Path(self.enterContext(TemporaryDirectory())) / "study"
        self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch.object(campaign.m, "stages", materials29.stages))
        self.enterContext(patch.object(campaign.m, "build", materials29.build))
        environment = dict(version="v1", selected={"one": {}}, digests={"one": "0" * 64})
        common = dict(host="ollama", models=["one"], environment=environment, effort=None,
                      max_output=2048, revision={})
        run = dict(profile="all", common=common, reader="local", tools=True,
                   rounds=1, focus_rounds=4, seed="0123456789abcdef")
        index = campaign.create(out, run)
        plans = (records23.load(path) for path in out.glob("*/plan.json"))
        self.assertEqual(sum(not r["reuse_of"] for plan in plans for r in plan["trials"]), 2241)
        offline = [dict(version="v1"), ConnectionRefusedError()]
        with (patch("hosts.api", side_effect=offline) as api, records23.dispatch_lock(out),
              self.assertRaises(ConnectionRefusedError)):
            campaign.collect(out, index, dispatch=True)
        self.assertEqual([call.args[0] for call in api.call_args_list], ["version", "tags"])
        for glob in ("*/issued/*", "*/receipts/*", "**/manifest.json"):
            self.assertFalse(list(out.glob(glob)))


    def test_native_turn_failure_then_resume_and_replay(self):
        from test_adapter28 import config as codex_config, review_trace, stream

        out = Path(self.enterContext(TemporaryDirectory())) / "study"
        self.enterContext(redirect_stdout(StringIO()))
        tasks = campaign.m.CHECK_TASKS
        common = dict(codex_config(), max_output=2048, revision={})
        env = common["environment"]
        env.update(auth="chatgpt", selected={"m": {}})
        run = dict(profile="check", common=common, reader="local", retry=False,
                   rounds=1, seed="0123456789abcdef")
        index = campaign.create(out, run)

        def turn(task):
            events = review_trace()
            events[-2]["item"]["text"] = answer(task)
            return CompletedProcess(["codex"], 0, stream(events))

        def metadata(*args):
            value = env["version"] if args == ("--version",) else "Logged in using ChatGPT"
            return CompletedProcess(args, 0, value, "")

        self.enterContext(patch("adapter30._metadata", side_effect=metadata))
        events = [turn(tasks[0]), OSError("host disconnected"), turn(tasks[2])]
        with patch("subprocess.run", side_effect=events) as cli:
            with records23.dispatch_lock(out), self.assertRaisesRegex(ValueError, "host failed"):
                campaign.collect(out, index, dispatch=True)
            self.assertEqual(cli.call_count, 2)
            self.assertFalse((out / "manifest.json").exists())
            with records23.dispatch_lock(out):
                campaign.progress(out)
                batches = campaign.collect(out, campaign.index_for(out), dispatch=True)
            rows = batches["check"][1]
            self.assertEqual([row["status"] for row in rows], ["ok", "error", "ok"])
            self.assertEqual(rows[0]["tokens"], 14191)
            self.assertEqual(campaign.collect(out, index), batches)
            self.assertEqual(cli.call_count, 3)
            for invocation in cli.call_args_list:
                args = invocation.args[0]
                self.assertIn('model_provider="openai"', args)
                self.assertIn("--ignore-user-config", args)
                self.assertIn("--ephemeral", args)
                self.assertIn('forced_login_method="chatgpt"', args)
                names = {"CODEX_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL"}
                self.assertTrue(names.isdisjoint(invocation.kwargs["env"]))
