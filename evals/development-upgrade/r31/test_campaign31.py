"""End-to-end host gates, isolated recovery and replay with synthetic native receipts."""
from contextlib import redirect_stdout
import csv
from io import StringIO
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from zipfile import ZipFile

import campaign31 as c
import journal31
import native31
from paper import encode, decode
import r31
import report31
from test_runner28 import answer
from test_transport31 import START, ANSWER, END, VERSION, stream
import transport31

MODEL = "gpt-example"
REV = "f" * 40


def response(text):
    message = dict(ANSWER, item=dict(ANSWER["item"], text=text))
    return dict(failure="", ns=123, saved=transport31.capture(stream([*START, message, END]), 0, VERSION))


def failure():
    saved = transport31.capture(stream([*START, dict(type="error", message="private-error")]), 1, VERSION)
    return dict(failure="", ns=456, saved=saved)


class Campaign(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.private = self.base / "private"
        self.first = self.private / "round-0001"
        self.verify = Mock(return_value=True)
        self.select = Mock(return_value=(VERSION, MODEL))
        self.check = response(answer(c.CHECK[1]))

    def run_batch(self, action="run", host=None, model=None):
        with redirect_stdout(StringIO()):
            return r31.execute(self.base, action, REV, model, select=self.select, request=host, verify=self.verify)

    def test_check_identity_before_every_intent(self):
        self.verify.side_effect = [True, False]
        host = Mock(return_value=self.check)
        self.assertEqual(self.run_batch(host=host), 2)
        self.assertEqual(self.verify.call_count, 2)
        host.assert_called_once()
        self.assertFalse((self.first / "1.issued").exists())
        [(meta, _, _)] = journal31.history(self.private, REV)
        self.assertEqual((meta["paused"], meta["unissued"]), ("adapter_changed", 20))

    def test_initialization_failure_leaves_no_broken_round(self):
        with patch("journal31.publish", side_effect=OSError), self.assertRaises(OSError):
            self.run_batch()
        self.assertFalse(self.first.exists())
        self.assertEqual(self.run_batch(host=Mock(return_value=failure())), 2)
        with patch("journal31.publish", side_effect=OSError), self.assertRaises(OSError):
            self.run_batch("repair")
        self.assertEqual(self.run_batch("score"), 0)

    def test_failed_preflight_cannot_unlock_or_auto_repeat(self):
        host = Mock(return_value=response("not-json-or-a-real-answer"))
        self.assertEqual(self.run_batch(host=host), 2)
        self.assertEqual(self.run_batch(), 2)
        self.assertEqual(self.run_batch("score"), 0)
        host.assert_called_once()
        self.select.assert_called_once()
        [(meta, rows, _)] = journal31.history(self.private, REV)
        self.assertEqual((meta["unissued"], rows[0]["status"]), (20, "invalid"))
        self.assertEqual(list(report31.pairs(rows)), [])
        with self.assertRaises(ValueError):
            self.run_batch("repair", model="gpt-another")

    def test_error_halts_then_whole_incomplete_blocks_only(self):
        invalid = response("private-wrong")
        host = Mock(side_effect=[self.check, invalid, invalid, invalid, invalid, failure()])
        self.assertEqual(self.run_batch(host=host), 2)
        self.assertEqual(host.call_count, 6)
        [(meta, rows, _)] = journal31.history(self.private, REV)
        self.assertEqual((meta["unissued"], meta["incomplete"]), (15, list(c.BLOCKS[1:])))
        self.assertEqual(len(list(report31.pairs(rows))), 3)
        self.assertEqual([r["status"] for r in rows], ["ok"] + 4 * ["invalid"] + ["error"])
        original = {p.name: p.read_bytes() for p in self.first.iterdir()}
        repair = Mock(side_effect=[self.check] + [invalid] * 17)
        self.assertEqual(self.run_batch("repair", repair), 0)
        self.assertEqual(repair.call_count, 18)
        self.assertEqual({p.name: p.read_bytes() for p in self.first.iterdir()}, original)
        self.assertEqual(self.run_batch("score"), 0)
        self.assertEqual(self.run_batch(), 0)
        self.assertEqual(self.select.call_count, 2)
        with self.assertRaises(ValueError):
            self.run_batch("repair")
        with ZipFile(self.base / "R31-Analysis.zip") as z:
            self.assertEqual(len(z.namelist()), 9)
            for name in z.namelist():
                self.assertNotIn("private-", z.read(name).decode())
            events = decode(z.read("round-0001/events.json").decode())
            self.assertEqual(events[-1]["events"][-1]["notice"], "unknown_error")
            self.assertNotIn("answer", encode(events))
            scored = list(csv.DictReader(StringIO(z.read("round-0001/scores.csv").decode())))
            self.assertEqual(scored[4]["review_scored"], "0")
            for key in ("review_misses", "false_positives"):
                self.assertEqual(scored[4][key], "")
            self.assertEqual(decode(z.read("round-0002/status.json").decode())["parent"], meta["root"])
            self.assertEqual(len(z.read("round-0002/pairs.csv").splitlines()), 20)

    def test_interruption_after_intent_is_unknown_never_resent(self):
        host = Mock(side_effect=[self.check, KeyboardInterrupt()])
        self.assertEqual(self.run_batch(host=host), 2)
        self.assertEqual(self.run_batch(), 2)
        [(meta, rows, _)] = journal31.history(self.private, REV)
        self.assertEqual((len(rows), meta["unissued"]), (1, 19))
        self.assertEqual(meta["unknown"], journal31.read(self.first / "1.issued"))
        self.select.assert_called_once()

    def test_receipt_edit_even_with_recomputed_checksum_and_wrong_revision_fail(self):
        self.run_batch(host=Mock(return_value=failure()))
        path = self.first / "0.json"
        payload = journal31.read(path)
        payload["receipt"]["ns"] += 1
        path.write_text(encode(dict(value=payload, sha256=c.fingerprint(payload))))
        with self.assertRaises(ValueError):
            self.run_batch("score")
        with self.assertRaises(ValueError):
            journal31.history(self.private, "a" * 40)

    def test_unknown_event_record_and_spurious_dispatched_file_fail_closed(self):
        self.run_batch(host=Mock(return_value=failure()))
        journal31.store(self.first / "1.issued", "forbidden")
        with self.assertRaises(ValueError):
            self.run_batch("score")
        receipt = failure()
        receipt["saved"]["events"][0]["unsafe"] = "private"
        with self.assertRaises(ValueError):
            c.evaluate(None, receipt, VERSION)


class Identity(TestCase):
    @patch("native31.adapter30._metadata")
    def test_requested_catalog_isolated_from_unrelated_malformed_entries(self, metadata):
        login = subprocess.CompletedProcess([], 0, "Logged in using ChatGPT", "")
        version = subprocess.CompletedProcess([], 0, VERSION, "")
        item = dict(slug=MODEL, supported_in_api=True, visibility="list",
                    supported_reasoning_levels=[dict(effort="low")])
        other = dict(item, slug="gpt-malformed", supported_reasoning_levels=None)
        catalog = subprocess.CompletedProcess([], 0, encode(dict(models=[item, other])), "")
        metadata.side_effect = [login, version, catalog, login, version,
                                login, subprocess.CompletedProcess([], 0, "codex-cli 0.999.0", ""),
                                subprocess.CompletedProcess([], 0, "Logged in with API key", "")]
        self.assertEqual(native31.select(MODEL), (VERSION, MODEL))
        self.assertTrue(native31.verified(VERSION))
        self.assertFalse(native31.verified(VERSION))
        self.assertFalse(native31.verified(VERSION))

    @patch("native31.adapter30.catalog")
    def test_no_alias_conflicts_or_automatic_model_substitution(self, catalog):
        ok = dict(efforts=["low"])
        entries = {"local-model": ok, "codex/gpt-example": ok, "gpt-next": ok}
        catalog.return_value = VERSION, entries
        self.assertEqual(native31.select(), (VERSION, MODEL))
        self.assertEqual(native31.select("gpt-next"), (VERSION, "gpt-next"))
        catalog.assert_called_with("codex", ["gpt-next", "codex/gpt-next"])
        for wrong in ("codex/gpt-example", "local-model", "gpt-absent"):
            with self.assertRaises(ValueError):
                native31.select(wrong)
        entries[MODEL] = dict(efforts=["high"])
        with self.assertRaises(ValueError):
            native31.select()

    @patch("native31.subprocess.run")
    def test_turn_has_strict_host_settings_and_no_retry_on_timeout(self, run):
        run.side_effect = subprocess.TimeoutExpired("codex", 180, output=stream(START).encode())
        with patch.dict("os.environ", dict(OPENAI_API_KEY="fake", OPENAI_BASE_URL="fake")):
            result = native31.request(MODEL, VERSION, "placeholder")
        run.assert_called_once()
        command = run.call_args.args[0]
        for option in ("--ignore-user-config", "--ephemeral", "read-only", MODEL, 'model_provider="openai"',
                       'forced_login_method="chatgpt"', "model_providers.openai.supports_websockets=false",
                       "features.unbounded_connection_retries=false"):
            self.assertIn(option, command)
        self.assertNotIn("OPENAI_API_KEY", run.call_args.kwargs["env"])
        self.assertNotIn("OPENAI_BASE_URL", run.call_args.kwargs["env"])
        self.assertEqual((result["failure"], len(result["saved"]["events"])), ("timeout", 2))
