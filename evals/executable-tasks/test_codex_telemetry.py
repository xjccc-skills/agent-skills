import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import codex_telemetry as telemetry


def metadata(arm="none", repeat=1, order=None, task="synthetic"):
    if order is None:
        order = (repeat - 1) * 3 + telemetry.ARMS.index(arm) + 1
    proof = {"state": "verified", "evidence": "synthetic receipt"}
    return {
        "schema_version": 1,
        "trial": {
            "trial_id": f"{task}-{repeat}-{arm}",
            "task_id": task,
            "repeat": repeat,
            "order": order,
            "arm": arm,
            "controls": {
                "host": "codex-cli test version",
                "model": "model-X",
                "reasoning": "medium",
                "budget": "test budget",
                "environment": "test synthetic fixture and sandbox",
                "fixture_sha256": "a" * 64,
                "prompt_sha256": "b" * 64,
                "oracle_sha256": "c" * 64,
            },
            "treatment": {
                "revision": arm,
                "skills_sha256": {"none": None, "full": "d" * 64, "lean": "e" * 64}[arm],
            },
        },
        "observation": {
            "exit_code": 0,
            "timed_out": False,
            "wall_seconds": 12.5,
            "cost_usd": None,
            "cost_evidence": None,
            "controls_evidence": dict(proof),
            "inventory_evidence": dict(proof),
            "load_evidence": dict(proof),
            "quality": {"passed": 3, "total": 4, "serious_errors": 1, "evidence": "graded synthetic tests"},
        },
    }


def trace(trial_id="thread1", usage=None, middle=None, finish=None):
    if usage is None:
        usage = {"input_tokens": 500, "cached_input_tokens": 450, "output_tokens": 50,
                 "reasoning_output_tokens": 10}
    if middle is None:
        middle = []
    if finish is None:
        finish = [{"type": "turn.completed", "usage": usage}]
    events = [{"type": "thread.started", "thread_id": trial_id},
              {"type": "turn.started"}, *middle, *finish]
    return ("\n".join(map(json.dumps, events)) + "\n").encode()


def item(lifecycle, item_id, item_type="command_execution"):
    return {"type": f"item.{lifecycle}", "item": {"id": item_id, "type": item_type}}


def record(meta, usage=None, middle=None, finish=None):
    return telemetry.collect(meta, trace(meta["trial"]["trial_id"], usage, middle, finish))


def plan(repeats=1):
    return {"schema_version": 1, "trials": [
        metadata(arm, repeat)["trial"] for repeat in range(1, repeats + 1) for arm in telemetry.ARMS
    ]}


class CollectTests(unittest.TestCase):
    def test_only_receipt_usage_and_unique_tool_ids(self):
        middle = [item("started", "cmd"), item("updated", "cmd"), item("completed", "cmd"),
                  item("completed", "search", "web_search"),
                  item("completed", "call", "mcp_tool_call"),
                  item("completed", "edit", "file_change"),
                  {"type": "item.completed", "item": {
                      "id": "answer", "type": "agent_message", "text": "I used 999999 tokens"}}]
        result = record(metadata(), middle=middle)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["metrics"]["input_tokens"], 500)
        self.assertEqual(result["metrics"]["output_tokens"], 50)
        self.assertEqual(result["metrics"]["cached_input_tokens"], 450)
        self.assertEqual(result["metrics"]["reasoning_output_tokens"], 10)
        self.assertEqual(result["metrics"]["total_tokens"], 550)
        self.assertEqual(result["metrics"]["uncached_input_tokens"], 50)
        self.assertEqual(result["metrics"]["visible_tool_items"], 3)
        self.assertEqual(result["metrics"]["wall_seconds"], 12.5)
        self.assertIsNone(result["metrics"]["cost_usd"])
        telemetry.validate_record(result)

    def test_partial_usage_is_not_zero(self):
        result = record(metadata(), usage={"input_tokens": 100, "output_tokens": 20})
        self.assertEqual(result["status"], "completed")
        self.assertIsNone(result["metrics"]["cached_input_tokens"])
        self.assertIsNone(result["metrics"]["reasoning_output_tokens"])
        self.assertIsNone(result["metrics"]["uncached_input_tokens"])
        self.assertEqual(result["metrics"]["total_tokens"], 120)
        self.assertEqual(result["metrics"]["visible_tool_items"], 0)

    def test_failed_stopped_and_truncated_distinct(self):
        meta = metadata()
        meta["observation"]["exit_code"] = 1
        failure = record(meta, finish=[{"type": "turn.failed", "error": "no model response"}])
        self.assertEqual(failure["status"], "failed")
        self.assertIsNone(failure["metrics"]["visible_tool_items"])
        self.assertEqual(failure["metrics"]["wall_seconds"], 12.5)
        self.assertEqual(failure["observation"]["quality"]["passed"], 3)
        meta["observation"]["timed_out"] = True
        self.assertEqual(record(meta, finish=[])["status"], "timeout")
        meta["observation"]["exit_code"] = 0
        meta["observation"]["timed_out"] = False
        self.assertEqual(record(meta, finish=[])["status"], "incomplete")
        telemetry.validate_record(failure)

    def test_multiple_turns_preserve_receipts_without_summing(self):
        result = record(metadata(), finish=[
            {"type": "turn.completed", "usage": {"input_tokens": 100}},
            {"type": "turn.started"},
            {"type": "turn.completed", "usage": {"input_tokens": 200}},
        ])
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual([u["input_tokens"] for u in result["trace"]["completed_turn_usages"]], [100, 200])
        self.assertIsNone(result["metrics"]["input_tokens"])

    def test_duplicate_terminal_id_rejected_but_lifecycle_allowed(self):
        result = record(metadata(), middle=[item("completed", "dup"), item("completed", "dup")])
        self.assertEqual(result["status"], "incomplete")
        self.assertIn("duplicate_item_completion", result["trace"]["errors"])

    def test_malformed_stream_and_inconsistent_usage(self):
        result = telemetry.collect(metadata(), trace() + b"not-json\n")
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(result["trace"]["errors"]["malformed_event"], 1)
        result = record(metadata(), usage={"input_tokens": 20, "cached_input_tokens": 21})
        self.assertEqual(result["status"], "incomplete")

    def test_event_order_and_tools_after_terminal(self):
        usage = {"input_tokens": 12}
        events = [{"type": "turn.completed", "usage": usage},
                  {"type": "turn.started"}, {"type": "thread.started", "thread_id": "x"}]
        raw = ("\n".join(map(json.dumps, events)) + "\n").encode()
        result = telemetry.collect(metadata(), raw)
        self.assertEqual(result["status"], "incomplete")
        self.assertIn("event_order", result["trace"]["errors"])
        self.assertEqual(result["trace"]["completed_turn_usages"][0]["input_tokens"], 12)
        self.assertIsNone(result["metrics"]["input_tokens"])
        result = record(metadata(), finish=[
            {"type": "turn.completed", "usage": usage},
            item("completed", "late"),
        ])
        self.assertEqual(result["status"], "incomplete")
        self.assertIsNone(result["metrics"]["visible_tool_items"])
        result = record(metadata(), middle=[item("completed", "done"), item("started", "done")])
        self.assertEqual(result["status"], "incomplete")

    def test_unknown_cost_and_bad_counter(self):
        result = record(metadata(), usage={"input_tokens": False, "output_tokens": -2})
        self.assertIsNone(result["metrics"]["input_tokens"])
        self.assertIsNone(result["metrics"]["output_tokens"])
        meta = metadata()
        meta["observation"]["cost_usd"] = 0
        with self.assertRaisesRegex(ValueError, "external receipt"):
            record(meta)
        meta["observation"]["cost_evidence"] = "synthetic billed receipt"
        self.assertEqual(record(meta)["metrics"]["cost_usd"], 0)

    def test_inconsistent_record_is_rejected(self):
        result = record(metadata())
        result["metrics"]["input_tokens"] += 1
        with self.assertRaisesRegex(ValueError, "metric/receipt mismatch"):
            telemetry.validate_record(result)


class SummaryTests(unittest.TestCase):
    def test_complete_triples_and_matched_metric_subsets(self):
        records = []
        for repeat in (1, 2):
            for arm, count in zip(telemetry.ARMS, (100, 150, 120)):
                usage = {"input_tokens": count, "cached_input_tokens": 20, "output_tokens": 50}
                if repeat == 2 and arm == "lean":
                    del usage["cached_input_tokens"]
                records.append(record(metadata(arm, repeat), usage=usage))
        result = telemetry.summarize(plan(2), records)["tasks"]["synthetic"]
        self.assertEqual(result["eligible_triples"], 2)
        self.assertEqual(result["measured"]["input_tokens"]["means"], {"none": 100, "full": 150, "lean": 120})
        self.assertEqual(result["measured"]["cached_input_tokens"]["observed_triples"], 1)
        self.assertEqual(result["quality"]["results"]["none"]["tests_passed"], 6)
        self.assertIsNone(result["measured"]["reasoning_output_tokens"]["means"]["full"])

    def test_missing_failures_and_unverified_are_not_zero(self):
        records = [record(metadata("none")), record(metadata("full"), finish=[]) ]
        meta = metadata("lean", 2)
        meta["observation"]["load_evidence"]["state"] = "unverified"
        records.append(record(meta))
        report = telemetry.summarize(plan(2), records)
        task = report["tasks"]["synthetic"]
        self.assertEqual(task["eligible_triples"], 0)
        self.assertEqual(report["collected_trials"], 3)
        self.assertEqual(len(report["missing_trial_ids"]), 3)
        self.assertEqual(task["arm_status"]["full"], {"incomplete": 1, "missing": 1})
        self.assertEqual(task["arm_status"]["lean"], {"completed_unverified": 1, "missing": 1})
        self.assertEqual(task["all_observed_quality"]["full"]["tests_passed"], 3)
        self.assertIsNone(task["measured"]["input_tokens"]["means"]["none"])
        self.assertIn("Eligible/planned triples: 0/2", telemetry.markdown(report))

    def test_duplicate_id_session_and_controls_mismatch(self):
        result = record(metadata())
        with self.assertRaisesRegex(ValueError, "duplicate record"):
            telemetry.summarize(plan(), [result, result])
        other = telemetry.collect(metadata("full"), trace(result["trace"]["thread_ids"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate thread"):
            telemetry.summarize(plan(), [result, other])
        bad_plan = plan()
        bad_plan["trials"][1]["controls"]["model"] = "other"
        with self.assertRaisesRegex(ValueError, "mismatched controls"):
            telemetry.summarize(bad_plan, [])
        bad_plan = plan()
        bad_plan["trials"][1]["order"] = bad_plan["trials"][0]["order"]
        with self.assertRaisesRegex(ValueError, "duplicate trial id/order"):
            telemetry.summarize(bad_plan, [])

    def test_invalid_plan_missing_arms_or_duplicate_revision(self):
        incomplete = plan()
        del incomplete["trials"][2]
        with self.assertRaisesRegex(ValueError, "all three arms"):
            telemetry.summarize(incomplete, [])
        same_bundle = plan()
        same_bundle["trials"][2]["treatment"]["skills_sha256"] = same_bundle["trials"][1]["treatment"]["skills_sha256"]
        with self.assertRaisesRegex(ValueError, "identical full and lean"):
            telemetry.summarize(same_bundle, [])

    def test_high_level_control_unknown(self):
        for key, unknown in (("model", "unknown"), ("host", "codex-cli unknown"),
                             ("reasoning", "<未确认>"), ("budget", "unspecified"),
                             ("environment", "unknown host"), ("environment", "N/A")):
            with self.subTest(key=key, unknown=unknown):
                run_plan = plan()
                records = [record(metadata(arm)) for arm in telemetry.ARMS]
                for trial in run_plan["trials"]:
                    trial["controls"][key] = unknown
                for result in records:
                    result["trial"]["controls"][key] = unknown
                self.assertEqual(telemetry.summarize(run_plan, records)["tasks"]["synthetic"]["eligible_triples"], 0)

    def test_normalized_summary_labels_source(self):
        report = telemetry.summarize(plan(), [record(metadata(arm)) for arm in telemetry.ARMS])
        self.assertEqual(report["measurement_source"], "normalized_records_only")
        self.assertIn("normalized_records_only", telemetry.markdown(report))

    def test_quality_denominator_mismatch_is_rejected(self):
        records = [record(metadata(arm)) for arm in telemetry.ARMS]
        records[1]["observation"]["quality"]["total"] = 5
        with self.assertRaisesRegex(ValueError, "denominator"):
            telemetry.summarize(plan(), records)


class BatchTests(unittest.TestCase):
    def test_collect_all_with_unknown_and_missing_observation(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for arm in ("none", "full", "lean"):
                meta = metadata(arm)
                directory = root / meta["trial"]["trial_id"]
                directory.mkdir()
                if arm != "full":
                    (directory / "observation.json").write_text(json.dumps(meta["observation"]))
                if arm != "lean":
                    (directory / "trace.jsonl").write_bytes(trace(meta["trial"]["trial_id"]))
            report = telemetry.collect_all(plan(), root)
            self.assertEqual(report["collected_trials"], 2)
            self.assertEqual(report["measurement_source"], "raw_codex_jsonl_reparsed")
            self.assertEqual(report["traces_without_observation"], ["synthetic-1-full"])
            self.assertEqual(report["tasks"]["synthetic"]["arm_status"]["lean"], {"incomplete": 1})
            self.assertEqual(report["trial_records"][0]["trace"]["sha256"], telemetry.parse_trace(
                (root / "synthetic-1-none" / "trace.jsonl").read_bytes())["sha256"])

    def test_rejects_path_escape_and_other_host(self):
        unsafe = plan()
        unsafe["trials"][0]["trial_id"] = "../outside"
        with self.assertRaisesRegex(ValueError, "invalid trial/task id"):
            telemetry.validate_plan(unsafe)
        other = metadata()
        other["trial"]["controls"]["host"] = "other-host"
        with self.assertRaisesRegex(ValueError, "Codex CLI receipts only"):
            record(other)
        with TemporaryDirectory() as tmp, TemporaryDirectory() as outside:
            root = Path(tmp)
            (root / metadata()["trial"]["trial_id"]).symlink_to(outside, target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "receipt symlink"):
                telemetry.collect_all(plan(), root)


    def test_rejects_aliases_within_receipt_tree(self):
        for link in ("symlink", "hardlink"):
            with self.subTest(link=link), TemporaryDirectory() as tmp:
                root = Path(tmp)
                run_plan = plan()
                paths = []
                for trial in run_plan["trials"]:
                    directory = root / trial["trial_id"]
                    directory.mkdir()
                    (directory / "trace.jsonl").write_bytes(trace(trial["trial_id"]))
                    paths.append(directory / "observation.json")
                paths[0].write_text(json.dumps(metadata()["observation"]))
                if link == "symlink":
                    paths[1].symlink_to(paths[0])
                else:
                    os.link(paths[0], paths[1])
                with self.assertRaisesRegex(ValueError, link):
                    telemetry.collect_all(run_plan, root)


if __name__ == "__main__":
    unittest.main()
