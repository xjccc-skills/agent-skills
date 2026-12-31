"""Offline transport fixtures plus real CLI builds, scoring and request matching."""
from contextlib import redirect_stderr, redirect_stdout
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from engine19 import ARMS, MODELS, OWNERS, PINS, VERSION, host, sequence
from local19 import main
from replay19 import pair
from test_engine import fake


class Local(unittest.TestCase):
    def test_select_all_and_replay_offline(self):
        def transport(op, body=None):
            if op == "version":
                return {"version": "test"}
            if op == "ps":
                return {"models": []}
            if op == "tags":
                return {"models": [dict(name=n, digest="f"*64) for n in ("local:a", "local:b", "bad:cloud")]}
            if op == "show":
                self.assertNotIn("cloud", body["model"])
                return {"model_info": {"general.architecture": "local"}, "capabilities": ["completion"]}
            if op == "chat":
                return fake(op, body)
            if op == "generate":
                self.assertEqual(body["keep_alive"], 0)
                return {}
            raise AssertionError(op)

        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            run, replay = Path(tmp)/"run", Path(tmp)/"replay"
            args = ["local19", "--all", "--arms", "r19", "--tasks", "B", "--out", str(run)]
            with patch.object(host, "api", side_effect=transport), patch.object(sys, "argv", args):
                self.assertEqual(main(), 1)
            self.assertIn("bad:cloud", (run/"errors.json").read_text())
            self.assertEqual(len((run/"summary.csv").read_text().splitlines()), 3)
            args = ["local19", "--replay", str(run/"records.jsonl"), "--out", str(replay)]
            with patch.object(host, "api", side_effect=AssertionError), patch.object(sys, "argv", args):
                self.assertEqual(main(), 0)
            for f in ("summary.csv", "totals.csv"):
                self.assertEqual((run/f).read_bytes(), (replay/f).read_bytes())

    def test_assignment_integrity(self):
        rows = []
        job = 0
        for i, tier in enumerate(MODELS):
            for task in OWNERS:
                for repeat in (1, 2):
                    job += 1
                    for pos, arm in enumerate(sequence(task, i, repeat), 1):
                        rows.append(dict(tier=tier, model=MODELS[tier], digest=PINS[tier], task=task,
                                         version=VERSION, job=job, repeat=repeat, arm=arm, position=pos))
        self.assertEqual(len(pair(rows)), len(ARMS)*12)
        for change in [dict(job=2), dict(position=2), dict(repeat=2), dict(version="wrong")]:
            with self.assertRaises(ValueError):
                pair([dict(rows[0], **change), *rows[1:]])
        with self.assertRaises(ValueError):
            pair(rows[:-1])

    def test_single_sheet_exact_text_and_incomplete_response(self):
        import json
        from local19 import HERE, one_sheet
        from test_station import FIX
        response = dict(model="example", done=True, done_reason="stop", eval_count=23,
                        prompt_eval_count=30, message=dict(content=json.dumps(
                            {k: "return " + value for k, value in FIX.items()})))
        with tempfile.TemporaryDirectory() as tmp, patch.object(host, "api", return_value=response) as api:
            result = one_sheet("example", "a"*64, "test", Path(tmp)/"good")
            self.assertEqual(api.call_args.args[1]["messages"], [
                dict(role="user", content=(HERE/"TRY.md").read_text())])
            self.assertEqual((result["tokens"], result["complete"], result["missed"]), (53, 2, 0))
            response["done_reason"] = "length"
            response.pop("eval_count")
            result = one_sheet("example", "a"*64, "test", Path(tmp)/"bad")
            self.assertEqual((result["tokens"], result["complete"], result["missed"]), ("", 0, ""))
            self.assertTrue(result["invalid"])
