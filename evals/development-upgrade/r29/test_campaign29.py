"""Exercise full local runs with the ordinary scoring and receipt paths, no inference."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import materials29 as m
import r29
from paper import digest, encode
from records23 import load
from test_runner28 import answer, config, from_csv, replied


class Papers(TestCase):
    def test_frozen_original_r28_including_tool_menus_and_retries(self):
        manifest = load(m.BASE / "manifest.json")
        for reader in ("local", "tool"):
            records = []
            cfg = dict(config(tasks=m.prior.SUITES["all"]), reader=reader)
            book = m.Book(cfg)
            for task in cfg["tasks"]:
                for mode in ("fixed", "demand"):
                    row = dict(task=task, mode=mode, arm="V")
                    paper = book.opening(row)
                    menu = book.offered(row)
                    more = book.followup(row, paper, list(menu), paper.text)
                    records.append(encode([task, mode, paper.text, paper.metadata(), menu,
                                           more.text, more.metadata()]))
            self.assertEqual(digest(encode(sorted(records)).encode()), manifest[reader])

    def test_four_rounds_balance_positions_and_predecessors(self):
        self.assertEqual(len(set(m.CORE)), 24)
        self.assertTrue(set(m.CORE) <= set(m.prior.SUITES["all"]))
        self.assertTrue({"plus-money1", "plus-money2", "plus-money3", "plus-money4"} <= set(m.CORE))
        for study in ("main", "impact"):
            arms = m.ARMS[study]
            cfg = dict(config(study, ["plus-money2"]), repeats=4, stage=study, mode="both",
                       reader="local", guarded=False, quick=False)
            plan, _, papers = m.build(cfg)
            tasks = plan["trials"]
            self.assertEqual(len(tasks), 32)
            for arm in arms:
                for mode in ("fixed", "demand"):
                    subset = [r for r in tasks if r["mode"] == mode and r["arm"] == arm]
                    self.assertEqual(sorted(r["position"] for r in subset), [1, 2, 3, 4])
                    self.assertEqual(sorted(r["block"] for r in subset), [1, 1, 2, 2])
                    self.assertEqual(len({papers[r["id"]].text for r in subset}), 1)
                    self.assertNotRegex(papers[subset[0]["id"]].text, r"R2[789]|plus-money2|hidden\.")
            order = [r for r in tasks if r["mode"] == "demand"]
            pairs = [(a["arm"], b["arm"]) for a, b in zip(order, order[1:]) if b["position"] != 1]
            self.assertEqual(len(set(pairs)), 12)


class Campaign(TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(TemporaryDirectory())) / "study"
        self.log = self.enterContext(redirect_stdout(StringIO()))
        self.args = ["run", "--out", str(self.out)]
        self.host = self.enterContext(patch("r29.select", return_value=(["one"], {})))
        self.titles = {m.prior.question(t).splitlines()[0]: t for t in m.prior.SUITES["all"]}

    def model(self, cfg, model, prompt, pages=None):
        if cfg["study"] == "probe":
            task, = [t for t in cfg["tasks"] if m.prior.question(t) in prompt]
            keys = list(m.prior.expected(task))
            stamps = {k: pages[k].split()[-1] for k in keys}
            raw = encode(dict(answer=stamps, ready=True))
        else:
            task, = [t for title, t in self.titles.items() if title in prompt]
            keys = []
            raw = "{" if task == "plus-money2" and "上次答卷" not in prompt else answer(task)
        return replied(raw) if pages is None else (*replied(raw), keys, [])

    def test_offline_counts_explicit_models_and_never_guesses_the_catalog_size(self):
        self.assertEqual(r29.main(["budget", "--offline", "--all"]), 0)
        self.assertNotIn("Total:", self.log.getvalue())
        self.assertEqual(r29.main(["budget", "--offline", "--models", "one", "two"]), 0)
        self.assertIn("Total: 354 first, 696 max attempts", self.log.getvalue())
        with self.assertRaises(ValueError):
            r29.main(["budget", "--offline", "--models", "one", "one"])
        self.host.assert_not_called()

    def test_all_stages_and_all_models_without_scoring_references(self):
        with patch("host23.request", side_effect=self.model) as plain, patch(
                "receipts26.request", side_effect=self.model) as tool:
            self.assertEqual(r29.main(["budget", "--profile", "all", "--offline"]), 0)
            self.host.assert_not_called()
            plain.assert_not_called()
            tool.assert_not_called()
            self.assertEqual(r29.main(self.args + ["--profile", "all"]), 0)
            self.assertEqual(tool.call_count + plain.call_count, 2241 + 4 * 7 + 8 * 3)
            self.assertTrue(self.host.call_args.args[0].all)
        total, = [r for r in from_csv(self.out, "usage") if r["stage"] == "total"]
        self.assertEqual(int(total["first_sent"]), 2241)
        self.assertEqual(int(total["tokens"]), 20 * (2241 + 4 * 7 + 8 * 3))
        self.assertEqual(len(from_csv(self.out / "main", "summary")), 138 * 8)
        self.assertEqual(len(from_csv(self.out / "impact", "summary")), 24 * 8)
        for stage in ("open", "guarded"):
            self.assertEqual(len(from_csv(self.out / stage, "summary")), 288)
        focus = from_csv(self.out / "focus", "summary")
        self.assertEqual(len(focus), 168)
        self.assertTrue(all(r["complete"] == "1" for r in focus))
        self.assertFalse(any(r["arm"] == "A" and r["mode"] == "demand" for r in focus))
        self.assertTrue(all(r["level"] for r in focus if r["arm"] == "V" and r["mode"] == "demand"))
        pairs = [r for r in from_csv(self.out, "pairs") if r["removed_skill"]]
        self.assertEqual(Counter(r["removed_skill"] for r in pairs), {s: 2 for s in m.prior.SKILLS})
        self.assertTrue(all(r["pairs"] == "24" for r in pairs))
        self.assertIn("impact/REPORT.md", (self.out / "REPORT.md").read_text(encoding="utf-8"))

    def test_two_models_replay_archive_and_independent_root(self):
        self.host.return_value = ["one", "two"], {}
        with patch("host23.request", side_effect=self.model) as host:
            self.assertEqual(r29.main(self.args + ["--no-tools", "--focus-rounds", "1"]), 0)
            self.assertEqual(host.call_count, 2 * (3 + 42 + 7))
        self.assertEqual({r["model"] for r in from_csv(self.out, "models")}, {"one", "two"})
        root = load(self.out / "manifest.json")["root"]
        self.host.reset_mock()
        original = (self.out / "models.csv").read_bytes()
        (self.out / "models.csv").write_text("stale", encoding="utf-8")
        self.assertEqual(r29.main(["pack", str(self.out), "--expect-root", root]), 0)
        if os.name == "posix":
            self.assertEqual(self.out.with_suffix(".zip").stat().st_mode & 0o077, 0)
        with self.assertRaises(FileExistsError):
            r29.main(["pack", str(self.out)])
        restored = self.out.parent / "restored"
        with ZipFile(self.out.with_suffix(".zip")) as archive:
            archive.extractall(restored)
        self.assertEqual(r29.main(["score", str(restored), "--expect-root", root]), 0)
        self.assertEqual((restored / "models.csv").read_bytes(), original)
        for path in ("REPORT.md", "preflight.csv", "pairs.csv", "focus/summary.csv"):
            self.assertEqual((restored / path).read_bytes(), (self.out / path).read_bytes())
        with self.assertRaises(ValueError):
            r29.main(["score", str(restored), "--expect-root", "0" * 64])
        next((restored / "check" / "receipts").glob("*.json")).write_text("{}", encoding="utf-8")
        with self.assertRaises(ValueError):
            r29.main(["score", str(restored)])
        self.host.assert_not_called()

    def test_interrupted_retry_and_first_request_are_never_reissued(self):
        with patch("host23.request", side_effect=[replied("{"), KeyboardInterrupt]), self.assertRaises(KeyboardInterrupt):
            r29.main(self.args + ["--profile", "check", "--no-tools"])
        with patch("host23.request", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            r29.main(["resume", str(self.out)])
        self.assertEqual(r29.main(["progress", str(self.out)]), 0)
        self.assertIn("unissued=1 first_unknown=1 retry_unknown=1", self.log.getvalue())
        with patch("host23.request", side_effect=self.model) as host:
            self.host.return_value = ["one"], {"version": "different"}
            with self.assertRaises(ValueError):
                r29.main(["resume", str(self.out)])
            host.assert_not_called()
            self.host.return_value = ["one"], {}
            self.assertEqual(r29.main(["resume", str(self.out)]), 1)
            self.assertEqual(host.call_count, 1)
            with self.assertRaises(ValueError):
                r29.main(["resume", str(self.out)])
        rows = from_csv(self.out / "check", "summary")
        self.assertEqual([r["status"] for r in rows], ["missing", "missing", "ok"])
        self.assertEqual([r["tokens"] for r in rows], ["", "", "20"])
        total, = [r for r in from_csv(self.out, "usage") if r["stage"] == "total"]
        self.assertEqual((total["tokens"], total["measured_tokens"]), ("", "40"))

    def test_modified_future_paper_blocks_resume_before_first_new_request(self):
        with patch("host23.request", side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            r29.main(self.args + ["--profile", "core", "--no-tools"])
        next((self.out / "core" / "papers").glob("*.md")).write_text("changed", encoding="utf-8")
        with patch("host23.request") as host, self.assertRaises(ValueError):
            r29.main(["resume", str(self.out)])
        host.assert_not_called()
