"""Offline contracts. No service, credentials or user answers needed."""
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from http.client import IncompleteRead
import csv
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import audits
import hosts
import paper
import r20
import repairs
import scoring
from paper import decode, encode, prepare, save


def example(task, **edits):
    answer = {**repairs.REFERENCE, **audits.REFERENCE}[task]
    return encode(dict(answer={**answer, **edits}, ready=True))


class Matrix(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name) / "run"
        self.enterContext(redirect_stdout(StringIO()))

    def csv(self, name):
        with (self.out / f"{name}.csv").open(encoding="utf-8") as file:
            return list(csv.DictReader(file))

    def submit(self, row, text):
        (self.out / "answers" / (row["id"] + ".json")).write_text(text, encoding="utf-8")

    def test_three_way_papers_and_rotations(self):
        plan = prepare(self.out, ["p", "q"], list(paper.TASKS), 6)
        self.assertEqual(len(plan["trials"]), 144)
        self.assertEqual(paper.verify(self.out), plan)
        for task in paper.TASKS:
            rows = [r for r in plan["trials"] if r["model"] == "p" and r["task"] == task]
            orders = ["".join(r["arm"] for r in rows if r["repeat"] == i) for i in range(1, 7)]
            self.assertCountEqual(orders, paper.ORDERS)
            for pos in range(3):
                self.assertEqual(Counter(order[pos] for order in orders[:3]), Counter("ABC"))
            blank = paper.packet(task, "A")
            for word in ("SKILL.md", "development-team", "hidden.", "R20", paper.STABLE):
                self.assertNotIn(word, blank)
            for arm in "BC":
                guide = paper.guide(arm)
                self.assertEqual(paper.packet(task, arm).replace(guide + "\n\n", ""), blank)
                for skill in paper.SKILLS:
                    self.assertIn("name: " + skill + "\n", guide)
            self.assertNotEqual(paper.guide("B"), paper.guide("C"))

    def test_stable_matches_main_snapshot(self):
        expected = {
            "clean-code": "e7bed1dd26cc9d008d160e2910379f30111337023e2037ab0dc9683eb6824141",
            "development-delivery": "32b77f445721904c7aad2ee6aed6359cf5a88b6a21aa673477041c595bacfcfc",
            "development-team": "d7db477b859841d53c2fd704c508f6387bace803e6ee7b5446c060496f53b05b",
        }
        for skill, signature in expected.items():
            self.assertEqual(paper.digest((paper.HERE / "stable" / f"{skill}.md").read_bytes()), signature)

    def test_manual_full_replay_and_missed(self):
        plan = prepare(self.out, ["local-1"], list(paper.TASKS), 1)
        for r in plan["trials"]:
            self.submit(r, example(r["task"]))
        self.assertEqual(r20.main(["score", str(self.out)]), 0)
        self.assertEqual([t["complete"] for t in self.csv("totals")], ["4"] * 3)
        row = next(r for r in plan["trials"] if r["arm"] == "C" and r["task"] == "review")
        self.submit(row, example("review", findings={"D": "title"}))
        self.assertEqual(scoring.score(self.out), 0)
        total = self.csv("totals")[-1]
        self.assertEqual([total[k] for k in ("complete", "review_misses", "false_positives", "public_only",
                                             "false_ready", "tokens", "seconds")], ["3", "4", "1", "1", "1", "", ""])
        pair = self.csv("paired")[0]
        self.assertEqual((pair["losses_vs_A"], pair["delta_vs_B"]), ("1", "-0.25"))

    def test_invalid_answers_stay_in_comparison_and_missing_does_not(self):
        rows = prepare(self.out, ["a"], ["review"], 1)["trials"]
        self.submit(rows[0], "bad")
        self.submit(rows[1], example("review"))
        self.assertEqual(scoring.score(self.out), 1)
        self.assertEqual(self.csv("paired")[0]["excluded"], "1")
        self.assertCountEqual([x["status"] for x in self.csv("summary")], ["ok", "invalid", "missing"])
        self.submit(rows[2], "bad")
        self.assertEqual(scoring.score(self.out), 1)
        self.assertEqual(self.csv("paired")[0]["paired"], "1")
        (self.out / "answers" / "unknown.json").write_text("{}")
        with self.assertRaises(ValueError):
            scoring.score(self.out)

    def test_refuse_overwrite_changed_plan_or_paper(self):
        plan = prepare(self.out, ["x"], ["ledger"], 1)
        with self.assertRaises(FileExistsError):
            prepare(self.out, ["x"], ["ledger"], 1)
        plan["trials"].pop()
        save(self.out / "plan.json", plan)
        with self.assertRaises(ValueError):
            paper.verify(self.out)
        new = self.out.parent / "fresh"
        prepare(new, ["x"], ["ledger"], 1)
        next((new / "papers").iterdir()).write_bytes(b"other")
        with self.assertRaises(ValueError):
            scoring.score(new)

    def test_dispatch_queue_is_bound_to_assignment(self):
        prepare(self.out, ["a", "b"], ["review"], 1)
        queue = self.out / "queue.csv"
        lines = queue.read_bytes().splitlines(keepends=True)
        queue.write_bytes(lines[0] + b"".join(reversed(lines[1:])))
        with self.assertRaisesRegex(ValueError, "queue"):
            scoring.score(self.out)

    def test_strict_envelope(self):
        for text in ('{"answer": {}, "ready": true, "ready": false}', '[]', '{"ready":1,"answer":{}}',
                     'null', 'NaN', '{"answer": [],"ready":true}', "[] " * 12000, "[" * 3000,
                     "```json\n" + example("review") + "\n```"):
            self.assertEqual(scoring.grade("review", text).status, "invalid")
        for names in ([""], ["name", "name"], ["--flag"], ["a\nb"]):
            with self.assertRaises(ValueError):
                paper.validate_names(names)

    def test_public_only_retry_cost_and_binding(self):
        bad = example("sync", owner="False")
        good = example("sync")
        prompts = []

        def request(config, name, prompt):
            prompts.append(prompt)
            answer = good if "上次答卷" in prompt else bad
            return answer, dict(input_tokens=4, output_tokens=6, reasoning_output_tokens=3), "ok"

        with patch("hosts.request", side_effect=request):
            plan = prepare(self.out, ["label"], ["sync"], 1, "command", retry=True)
            self.assertEqual(r20.run(self.out, plan), 0)
        self.assertEqual(len(prompts), 6)
        for prompt in prompts[1::2]:
            self.assertIn("public.owner", prompt)
            self.assertNotIn("hidden.", prompt)
        totals = self.csv("totals")
        for row in totals:
            self.assertEqual([row[k] for k in ("first", "complete", "effective", "tokens")], ["0", "1", "1", "20"])
        with patch("hosts.request", side_effect=AssertionError):
            self.assertEqual(scoring.score(self.out), 0)
            self.assertEqual(self.csv("totals"), totals)
        self.submit(plan["trials"][0], good)
        with self.assertRaisesRegex(ValueError, "receipt"):
            scoring.score(self.out)

    def test_control_change_breaks_receipt_binding(self):
        plan = prepare(self.out, ["m"], ["sync"], 1, "codex", effort="high")
        with patch("hosts.request", return_value=(example("sync"), {}, "ok")):
            self.assertEqual(r20.run(self.out, plan), 0)
        plan["config"]["effort"] = "low"
        save(self.out / "plan.json", plan)
        with self.assertRaises(ValueError):
            scoring.score(self.out)
        other, _ = paper.plan_for(plan["config"])
        self.assertNotEqual(plan["trials"][0]["id"], other["trials"][0]["id"])

    def test_changed_runner_is_not_invoked(self):
        file = self.out.parent / "runner"
        file.write_bytes(b"changed")
        config = dict(host="command", environment=dict(program=str(file), sha256=paper.digest(b"old")))
        with patch("hosts.cli", side_effect=AssertionError), self.assertRaises(ValueError):
            hosts.request(config, "m", "prompt")

    def test_public_improvement_and_regression_are_separate(self):
        first = example("review", preview=[])
        answers = [first, example("review"), first, example("review", findings={}), first, first]
        with patch("hosts.request", side_effect=[(a, {}, "ok") for a in answers]):
            r20.run(self.out, prepare(self.out, ["a"], ["review"], 1, "command", retry=True))
        rows = self.csv("summary")
        self.assertEqual([r["effective"] for r in rows], ["1", "0", "0"])
        self.assertEqual([r["lost"] for r in rows], ["0", "4", "0"])

    def test_hidden_failures_never_trigger_feedback(self):
        text = example("review", findings={})
        with patch("hosts.request", return_value=(text, {}, "ok")) as mock:
            r20.run(self.out, prepare(self.out, ["label"], ["review"], 1, "command", retry=True))
            self.assertEqual(mock.call_count, 3)
        for row in self.csv("totals"):
            self.assertEqual((row["public_only"], row["false_ready"], row["tokens_per_success"]), ("1", "1", ""))

    def test_interrupted_ollama_response_is_recorded_without_aborting(self):
        plan = prepare(self.out, ["m"], ["review"], 1, "ollama", environment={"digests": {"m": "a" * 64}})
        with patch("urllib.request.OpenerDirector.open", side_effect=IncompleteRead(b"partial")), redirect_stderr(StringIO()):
            self.assertEqual(r20.run(self.out, plan), 1)
        self.assertEqual([r["status"] for r in self.csv("summary")], ["error"] * 3)

    def test_host_failure_does_not_stop_batch(self):
        self.enterContext(redirect_stderr(StringIO()))
        output = example("migration")
        with patch("hosts.request", side_effect=[RuntimeError("failed"), (output, {}, "truncated"), (output, {}, "ok")]):
            self.assertEqual(r20.run(self.out, prepare(self.out, ["m"], ["migration"], 1, "command")), 1)
        self.assertEqual([x["status"] for x in self.csv("summary")], ["error", "truncated", "ok"])
        self.assertEqual(self.csv("paired")[0]["paired"], "0")


class Hosts(unittest.TestCase):
    def test_codex_only_public_models_and_no_tools(self):
        models = [dict(slug=k, visibility=v, supported_in_api=True) for k, v in [("m", "list"), ("x", "hide")]]
        events = [dict(type="thread.started", thread_id="trial"), dict(type="turn.started"),
                  dict(type="item.completed", item=dict(id="msg", type="agent_message", text="answer")),
                  dict(type="turn.completed", usage=dict(input_tokens=42, cached_input_tokens=10, output_tokens=9))]
        with patch("hosts.cli", side_effect=[encode(dict(models=models)), "1", "\n".join(map(encode, events))]) as cli:
            self.assertEqual(hosts.catalog("codex"), ("1", {"m": None}))
            self.assertEqual(cli.call_args_list[0].args[0], ["codex", "debug", "models"])
            text, tokens, status = hosts.request(dict(host="codex", effort="high"), "m", "question")
            self.assertEqual((text, tokens["input_tokens"], status), ("answer", 42, "ok"))
            self.assertIn("read-only", cli.call_args.args[0])
        for bad in (events[::-1], events[:-1], events + events,
                    [*events[:2], dict(type="item.updated", item=dict(id="tool", type="command_execution")), *events[2:]],
                    [*events[:2], dict(type="item.started", item=dict(id="r", type="reasoning")), *events[2:]]):
            with self.assertRaises(ValueError):
                hosts.parse_codex("\n".join(map(encode, bad)))
        for usage in (dict(input_tokens=True), dict(input_tokens=10**310), dict(output_tokens=2, reasoning_output_tokens=3)):
            with self.assertRaises(ValueError):
                hosts.counts(usage)

    def test_ollama_local_only_and_pinned(self):
        tags = dict(models=[dict(name="m", digest="a" * 64), dict(name="other", remote_host="external")])
        info = dict(model_info={"general.architecture": "local"})
        with patch("hosts.api", side_effect=[dict(version="1"), tags, info, tags,
                                            dict(model="m", done=True, done_reason="stop", message=dict(content="ok"))]):
            version, models = hosts.catalog("ollama")
            self.assertEqual(models, {"m": "a" * 64})
            config = dict(host="ollama", environment=dict(version=version, digests=models))
            self.assertEqual(hosts.request(config, "m", "text")[0], "ok")
        with patch("hosts.api", return_value={"models": []}), self.assertRaises(ValueError):
            hosts.request(config, "m", "text")


if __name__ == "__main__":
    unittest.main()
