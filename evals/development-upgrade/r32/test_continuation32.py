"""Run the actual dispatcher on a sealed fixture, without a network or a model."""
from contextlib import redirect_stdout
import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import bootstrap32
import continuation32 as runner
import journal31
from paper import decode, encode
import r32
from records23 import dispatch_lock
from smoke32 import fixture, Synthetic

REVISION = "a" * 40


def contents(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


class Resume(TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="继续 R32 ")
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name) / "R31-Mac"
        self.out = self.base.parent / "R32-Mac"
        self.out.mkdir()
        self.origin = fixture(self.base)
        self.host = Synthetic(self.origin)
        self.state = runner.state_path(self.base, self.origin)
        self.legacy = self.base / "private" / "round-0001"
        self.review = self.base / "R31-Review.json"
        self.before = contents(self.base)

    def execute(self, live=True):
        with redirect_stdout(StringIO()):
            return r32.execute(self.base, self.out, REVISION, live=live, host=self.host)

    def read(self, name="status.json"):
        with ZipFile(self.out / "R32-Analysis.zip") as archive:
            data = archive.read(name).decode()
        return decode(data) if name.endswith(".json") else list(csv.DictReader(StringIO(data)))

    def test_exact_suffix_and_repeat_even_with_another_launcher(self):
        self.assertEqual(self.execute(), 0)
        trials = self.origin.trials
        self.assertEqual([t.row["id"] for t in trials[4:]], self.host.calls)
        self.assertEqual([t.block[0] for t in trials[4:]], 9 * ["pilot"] + 8 * ["impact"])
        self.assertEqual(contents(self.base), self.before)
        self.host = None
        self.out = self.out.parent / "新副本"
        self.out.mkdir()
        self.assertEqual(self.execute(), 0)
        self.assertEqual(self.execute(live=False), 0)
        self.assertEqual(self.read()["formal"]["passed"], 20)
        self.assertEqual(self.read()["continued"]["receipts"], 17)
        self.assertEqual(self.read()["unknown"], [])
        self.assertEqual(self.read("R31-Review.json"), self.origin.review)
        self.assertEqual(len(self.read("pairs.csv")), 22)
        self.assertEqual(len(self.read("strict-pairs.csv")), 19)
        self.assertEqual(sum(p["block_warning"] == "1" for p in self.read("pairs.csv")), 3)
        self.assertEqual(contents(self.base), self.before)
        with ZipFile(self.out / "R32-Analysis.zip") as z:
            for name in z.namelist():
                data = z.read(name)
                for word in (b'private-', b'"answer":', str(self.base).encode(), self.origin.root.encode()):
                    self.assertNotIn(word, data)

    def test_score_offline_recovers_missing_review_and_separates_cost(self):
        self.review.unlink()
        self.host = None
        self.assertEqual(self.execute(live=False), 0)
        self.assertFalse(self.review.exists())
        self.assertFalse(self.state.exists())
        report = self.read()
        self.assertFalse(report["prior_review_verified"])
        self.assertEqual(self.read("R31-Review.json"), self.origin.review)
        self.assertEqual(report["original"]["official_passed"], 2)
        self.assertEqual(report["original"]["paired_blocks"], 0)
        self.assertEqual(report["formal"]["passed"], 3)
        self.assertEqual(report["formal"]["recognized"], 10)
        self.assertEqual(report["formal"]["notices"], 12)
        self.assertEqual(report["formal"]["timeouts"], 10)
        self.assertEqual(report["formal"]["fallbacks"], 3)
        self.assertEqual(report["all"]["fallbacks"], 4)
        self.assertEqual((report["formal"]["tokens"], report["all"]["tokens"]), (40831, 53376))
        self.assertEqual(report["unissued"], 17)
        self.assertEqual(len(self.read("strict-pairs.csv")), 0)
        self.assertEqual(len(self.read("pairs.csv")), 3)
        scores = self.read("scores.csv")
        self.assertEqual([scores[3][k] for k in ("transport","original_status","status")], ["warning","error","ok"])
        costs = self.read("costs.csv")
        self.assertEqual([r["guide_input_delta"] for r in costs[1:]], ["484", "0", "830"])
        self.assertEqual([r["guide_bytes"] for r in costs[1:]], ["2404", "0", "3996"])
        for row in costs:
            self.assertEqual(int(row["usage_tokens"]), int(row["usage_input"]) + int(row["usage_output"]))
            self.assertEqual(int(row["prompt_bytes"]),
                             sum(int(row[k]) for k in ("public_bytes", "guide_bytes", "separator_bytes")))

    def test_moved_or_rewound_state_cannot_repeat_or_replace_report(self):
        with patch.object(self.host, "verified", side_effect=[True, False]):
            self.assertEqual(self.execute(), 2)
        self.host = None
        prior = contents(self.out)
        moved = self.state.rename(self.state.with_name("moved"))
        for live in (True, False):
            with self.assertRaises(ValueError):
                self.execute(live)
        self.assertFalse(self.state.exists())
        moved.rename(self.state)
        path = self.state / "continuation.json"
        state = journal31.read(path)
        state["attempts"] = []
        path.unlink()
        journal31.store(path, state)
        with self.assertRaises(ValueError):
            self.execute()
        self.assertEqual(prior, contents(self.out))

    def test_alias_private_directory_cannot_start_second_batch(self):
        alias = self.base.parent / "other" / "R31-Mac"
        alias.mkdir(parents=True)
        (alias / "private").symlink_to(self.base / "private", target_is_directory=True)
        self.base = alias
        with self.assertRaises(ValueError):
            self.execute()
        self.assertFalse(self.host.calls)

    def test_mismatch_repair_or_damaged_seal_blocks_dispatch(self):
        cases = [self.review, self.legacy / "root.json", self.legacy / "1.json", self.legacy / "plan.json"]
        for path in cases:
            old = path.read_bytes()
            path.write_text("{}")
            with self.assertRaises((ValueError, KeyError)):
                self.execute()
            path.write_bytes(old)
        (self.legacy.parent / "round-0002").mkdir()
        with self.assertRaises(ValueError):
            self.execute()
        self.assertFalse(self.host.calls)
        self.assertFalse(self.state.exists())

    def test_interruption_after_intent_skips_unknown_on_explicit_restart(self):
        original = self.host.request
        def interrupted(*args):
            original(*args)
            raise KeyboardInterrupt()
        with patch.object(self.host, "request", interrupted):
            self.assertEqual(self.execute(), 2)
        self.assertEqual(self.read()["unknown"], [4])
        self.assertEqual(self.read()["unissued"], 16)
        self.assertEqual(self.execute(), 2)
        self.assertEqual(self.read()["unknown"], [4])
        self.assertEqual(self.read()["unissued"], 0)
        self.assertEqual(self.host.calls, [t.row["id"] for t in self.origin.trials[4:]])
        self.assertEqual(self.read()["formal"]["scored"], 19)
        self.assertEqual(len(self.read("pairs.csv")), 19)

    def test_host_error_keeps_measurement_but_excludes_block(self):
        original = self.host.request
        def failed(*args):
            result = original(*args)
            result["saved"]["returncode"] = 1
            return result
        with patch.object(self.host, "request", failed):
            self.assertEqual(self.execute(), 2)
        self.assertEqual(self.read()["continued"]["tokens"], 18)
        self.assertEqual(self.read()["continued"]["scored"], 0)
        self.assertEqual(self.read()["unissued"], 16)
        self.assertEqual(self.execute(), 2)
        self.assertEqual(len(self.host.calls), 17)
        self.assertEqual(len(self.read("pairs.csv")), 19)
        self.assertEqual(self.read("costs.csv")[5]["guide_input_delta"], "")

    def test_gate_failure_and_title_conflict_cannot_issue(self):
        with patch.object(self.host, "verified", return_value=False):
            self.assertEqual(self.execute(), 2)
        self.assertEqual(self.read()["unissued"], 17)
        with patch.object(self.host, "select", return_value=(self.origin.meta["version"], "gpt-other")):
            with self.assertRaises(ValueError):
                self.execute()
        self.assertFalse(self.host.calls)

    def test_mutated_state_or_concurrent_process_never_dispatches(self):
        with dispatch_lock(self.legacy.parent), self.assertRaises(ValueError):
            self.execute()
        with patch.object(self.host, "verified", return_value=False):
            self.assertEqual(self.execute(), 2)
        with dispatch_lock(self.state), self.assertRaises(ValueError):
            self.execute()
        file = self.state / "continuation.json"
        state = decode(file.read_text())
        state["value"]["attempts"].append({"id": "incorrect"})
        file.write_text(encode(state))
        with self.assertRaises(ValueError):
            self.execute()
        file.unlink()
        with self.assertRaises(ValueError):
            self.execute()
        self.assertFalse(self.host.calls)
