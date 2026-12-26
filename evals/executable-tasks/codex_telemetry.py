"""Collect and compare preplanned isolated Codex CLI trials without running them."""

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ARMS = ("none", "full", "lean")
TOKEN_FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")
DERIVED_FIELDS = ("total_tokens", "uncached_input_tokens")
METRIC_FIELDS = (*TOKEN_FIELDS, *DERIVED_FIELDS, "visible_tool_items", "wall_seconds", "cost_usd")
# These are observable CLI item categories, not necessarily all backend tool calls.
TOOL_TYPES = {"command_execution", "mcp_tool_call", "web_search", "collab_tool_call",
              "dynamic_tool_call"}
CONTROL_FIELDS = {"host", "model", "reasoning", "budget", "environment", "fixture_sha256",
                  "prompt_sha256", "oracle_sha256"}
TRIAL_FIELDS = {"trial_id", "task_id", "repeat", "order", "arm", "controls", "treatment"}
OBSERVATION_FIELDS = {"exit_code", "timed_out", "wall_seconds", "cost_usd", "cost_evidence",
                      "controls_evidence", "inventory_evidence", "load_evidence", "quality"}
PROOF_STATES = {"verified", "mismatch", "unverified"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def natural(value):
    return type(value) is int and value >= 0


def measured(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value)


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def fields(value, expected, label):
    require(isinstance(value, dict) and set(value) == expected, f"invalid {label} fields")


def validate_trial(trial):
    fields(trial, TRIAL_FIELDS, "trial")
    require(all(isinstance(trial[k], str) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", trial[k])
                for k in ("trial_id", "task_id")), "invalid trial/task id")
    require(natural(trial["repeat"]) and trial["repeat"] > 0 and natural(trial["order"])
            and trial["order"] > 0, "repeat/order must be positive integers")
    require(trial["arm"] in ARMS, "invalid arm")
    controls = trial["controls"]
    fields(controls, CONTROL_FIELDS, "controls")
    for key, value in controls.items():
        require(digest(value) if key.endswith("_sha256") else nonempty(value),
                f"invalid control: {key}")
    treatment = trial["treatment"]
    fields(treatment, {"revision", "skills_sha256"}, "treatment")
    require(nonempty(treatment["revision"]), "missing treatment revision")
    hashes = treatment["skills_sha256"]
    require(hashes is None if trial["arm"] == "none" else digest(hashes),
            "none arm must have no tested skill hash; skill arms require bundle hash")


def validate_proof(proof, name):
    fields(proof, {"state", "evidence"}, name)
    require(proof["state"] in PROOF_STATES and nonempty(proof["evidence"]),
            f"{name} needs state and evidence")


def validate_observation(observation):
    fields(observation, OBSERVATION_FIELDS, "observation")
    require(observation["exit_code"] is None or type(observation["exit_code"]) is int,
            "invalid exit code")
    require(type(observation["timed_out"]) is bool, "invalid timeout flag")
    for key in ("wall_seconds", "cost_usd"):
        require(observation[key] is None or measured(observation[key]), f"invalid {key}")
    require(observation["cost_evidence"] is None if observation["cost_usd"] is None
            else nonempty(observation["cost_evidence"]),
            "observed cost requires external receipt; unknown cost stays null")
    for key in ("controls_evidence", "inventory_evidence", "load_evidence"):
        validate_proof(observation[key], key)
    quality = observation["quality"]
    if quality is not None:
        fields(quality, {"passed", "total", "serious_errors", "evidence"}, "quality")
        require(natural(quality["passed"]) and natural(quality["total"])
                and 0 <= quality["passed"] <= quality["total"] and quality["total"] > 0,
                "invalid observed test counts")
        require(quality["serious_errors"] is None or natural(quality["serious_errors"]),
                "invalid serious error count")
        require(nonempty(quality["evidence"]), "test evidence required")


def completed_usage(event):
    usage = event.get("usage")
    if not isinstance(usage, dict):
        usage = {}
    return {key: usage.get(key) if natural(usage.get(key)) else None for key in TOKEN_FIELDS}


def valid_breakdown(usage):
    return all(usage[total] is None or usage[subtotal] is None or usage[subtotal] <= usage[total]
               for total, subtotal in (("input_tokens", "cached_input_tokens"),
                                       ("output_tokens", "reasoning_output_tokens")))


def parse_trace(raw):
    """Extract receipt fields only. Never interpret assistant text as telemetry."""
    errors = Counter()
    usages = []
    threads = []
    starts = 0
    turn_active = False
    items = {}
    completed_ids = set()
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line, object_pairs_hook=unique_keys)
            require(isinstance(event, dict) and nonempty(event.get("type")), "invalid event")
        except (ValueError, UnicodeError):
            errors["malformed_event"] += 1
            continue
        kind = event["type"]
        if kind == "thread.started":
            if threads or starts or turn_active or usages:
                errors["event_order"] += 1
            if nonempty(event.get("thread_id")):
                threads.append(event["thread_id"])
            else:
                errors["invalid_thread_id"] += 1
        elif kind == "turn.started":
            if len(threads) != 1 or turn_active:
                errors["event_order"] += 1
            starts += 1
            turn_active = True
        elif kind in {"turn.completed", "turn.failed"}:
            if not turn_active or len(threads) != 1:
                errors["event_order"] += 1
            turn_active = False
            if kind == "turn.completed":
                usages.append(completed_usage(event))
            else:
                errors[kind] += 1
        elif kind == "error":
            errors[kind] += 1
        elif kind in {"item.started", "item.updated", "item.completed"}:
            if not turn_active or len(threads) != 1:
                errors["event_order"] += 1
            item = event.get("item")
            if not isinstance(item, dict) or not nonempty(item.get("id")) or not nonempty(item.get("type")):
                errors["invalid_item"] += 1
                continue
            item_id, item_type = item["id"], item["type"]
            if item_id in items and items[item_id] != item_type:
                errors["item_type_conflict"] += 1
            if item_id in completed_ids and kind != "item.completed":
                errors["event_order"] += 1
            items[item_id] = item_type
            if kind == "item.completed":
                if item_id in completed_ids:
                    errors["duplicate_item_completion"] += 1
                completed_ids.add(item_id)

    tool_types = Counter(kind for kind in items.values() if kind in TOOL_TYPES)
    if len(threads) != 1:
        errors["expected_one_thread"] += 1
    if starts != 1 or len(usages) != 1 or turn_active:
        errors["expected_one_completed_turn"] += 1
    if any(item_id not in completed_ids for item_id, kind in items.items() if kind in TOOL_TYPES):
        errors["unfinished_tool_item"] += 1
    if len(usages) == 1 and not valid_breakdown(usages[0]):
        errors["invalid_usage_breakdown"] += 1
    return {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "thread_ids": threads,
        "turn_starts": starts,
        "completed_turn_usages": usages,
        "observed_tool_items": dict(sorted(tool_types.items())),
        "errors": dict(sorted(errors.items())),
    }


def run_status(observation, trace):
    if observation["timed_out"]:
        return "timeout"
    if observation["exit_code"] not in (0, None) or any(
            key in trace["errors"] for key in ("error", "turn.failed")):
        return "failed"
    if (observation["exit_code"] is None or trace["errors"] or
            len(trace["thread_ids"]) != 1 or trace["turn_starts"] != 1 or
            len(trace["completed_turn_usages"]) != 1):
        return "incomplete"
    return "completed"


def run_metrics(observation, trace, status):
    # Raw receipt data is preserved even for interrupted or multi-turn traces.
    # Only a completed one-shot run contributes a per-trial token/tool metric.
    metrics = dict.fromkeys(METRIC_FIELDS)
    if status == "completed":
        metrics.update(trace["completed_turn_usages"][0])
        input_tokens, output_tokens = metrics["input_tokens"], metrics["output_tokens"]
        cached = metrics["cached_input_tokens"]
        if input_tokens is not None and output_tokens is not None:
            metrics["total_tokens"] = input_tokens + output_tokens
        if input_tokens is not None and cached is not None:
            metrics["uncached_input_tokens"] = input_tokens - cached
        metrics["visible_tool_items"] = sum(trace["observed_tool_items"].values())
    metrics.update(wall_seconds=observation["wall_seconds"], cost_usd=observation["cost_usd"])
    return metrics


def require_codex_host(trial):
    require(trial["controls"]["host"].strip().lower().startswith("codex"),
            "this collector accepts Codex CLI receipts only; keep other hosts' usage separate")


def collect(metadata, raw):
    fields(metadata, {"schema_version", "trial", "observation"}, "metadata")
    require(metadata["schema_version"] == 1, "unsupported telemetry version")
    trial, observation = metadata["trial"], metadata["observation"]
    validate_trial(trial)
    require_codex_host(trial)
    validate_observation(observation)
    trace = parse_trace(raw)
    status = run_status(observation, trace)
    return {**metadata, "status": status, "trace": trace,
            "metrics": run_metrics(observation, trace, status)}


def validate_plan(plan):
    fields(plan, {"schema_version", "trials"}, "plan")
    require(plan["schema_version"] == 1 and isinstance(plan["trials"], list) and plan["trials"],
            "invalid trial plan")
    trial_map, blocks = {}, defaultdict(dict)
    orders = set()
    controls_by_task, treatments_by_task_arm = {}, {}
    for trial in plan["trials"]:
        validate_trial(trial)
        trial_id, task, arm = trial["trial_id"], trial["task_id"], trial["arm"]
        require(trial_id not in trial_map and trial["order"] not in orders, "duplicate trial id/order")
        orders.add(trial["order"])
        trial_map[trial_id] = trial
        block = blocks[(task, trial["repeat"])]
        require(arm not in block, "duplicate arm in comparison block")
        block[arm] = trial_id
        require(controls_by_task.setdefault(task, trial["controls"]) == trial["controls"],
                f"{task}: mismatched controls; report separately")
        key = (task, arm)
        require(treatments_by_task_arm.setdefault(key, trial["treatment"]) == trial["treatment"],
                f"{task}/{arm}: mixed revisions or bundles")
    require(all(set(block) == set(ARMS) for block in blocks.values()),
            "plan must contain all three arms per block")
    for task in controls_by_task:
        require(treatments_by_task_arm[(task, "full")]["skills_sha256"] !=
                treatments_by_task_arm[(task, "lean")]["skills_sha256"],
                f"{task}: identical full and lean bundles")
    return trial_map, blocks


def validate_record(record):
    """Check internal structure, not raw receipt authenticity; use collect-all for that."""
    fields(record, {"schema_version", "trial", "observation", "status", "trace", "metrics"}, "record")
    require(record["schema_version"] == 1, "unsupported telemetry version")
    validate_trial(record["trial"])
    require_codex_host(record["trial"])
    validate_observation(record["observation"])
    trace, metrics = record["trace"], record["metrics"]
    fields(trace, {"sha256", "thread_ids", "turn_starts", "completed_turn_usages",
                   "observed_tool_items", "errors"}, "trace")
    require(digest(trace["sha256"]) and natural(trace["turn_starts"])
            and isinstance(trace["thread_ids"], list) and all(map(nonempty, trace["thread_ids"]))
            and isinstance(trace["completed_turn_usages"], list), "invalid trace receipt")
    for usage in trace["completed_turn_usages"]:
        fields(usage, set(TOKEN_FIELDS), "turn usage")
        require(all(value is None or natural(value) for value in usage.values()), "invalid token receipt")
    require(isinstance(trace["observed_tool_items"], dict)
            and set(trace["observed_tool_items"]) <= TOOL_TYPES
            and all(natural(value) for value in trace["observed_tool_items"].values()),
            "invalid tool receipt")
    require(isinstance(trace["errors"], dict) and all(nonempty(key) and natural(value) and value > 0
                                                       for key, value in trace["errors"].items()),
            "invalid trace errors")
    usages = trace["completed_turn_usages"]
    require(len(usages) != 1 or valid_breakdown(usages[0]) or "invalid_usage_breakdown" in trace["errors"],
            "invalid usage breakdown")
    fields(metrics, set(METRIC_FIELDS), "metrics")
    for key, value in metrics.items():
        if value is not None:
            require(measured(value) if key in ("wall_seconds", "cost_usd") else natural(value),
                    f"invalid metric: {key}")
    observation = record["observation"]
    status = run_status(observation, trace)
    require(record["status"] == status, "run status/receipt mismatch")
    require(metrics == run_metrics(observation, trace, status), "metric/receipt mismatch")


def known_control(value):
    normalized = value.strip().lower()
    if normalized in {"", "-", "—", "n/a", "na", "null", "none"}:
        return False
    return not (re.search(r"\b(?:unknown|unverified|unspecified|placeholder|tbd)\b", normalized)
                or any(word in normalized for word in ("未确认", "未知", "待确认", "占位"))
                or re.search(r"<[^>]+>", normalized))


def eligible(record):
    proofs = ("controls_evidence", "inventory_evidence", "load_evidence")
    # Unknown placeholders in any comparison control cannot establish equality.
    return (record["status"] == "completed"
            and all(map(known_control, record["trial"]["controls"].values()))
            and all(record["observation"][key]["state"] == "verified" for key in proofs))


def triple_metrics(triples):
    """Compare each measurement on exactly the same eligible complete triple subset."""
    result = {}
    for key in METRIC_FIELDS:
        observed = [block for block in triples if all(
            block[arm]["metrics"][key] is not None for arm in ARMS)]
        means = {arm: (sum(block[arm]["metrics"][key] for block in observed) / len(observed)
                       if observed else None) for arm in ARMS}
        result[key] = {"observed_triples": len(observed), "means": means,
                       "delta_vs_none": {arm: (means[arm] - means["none"] if observed else None)
                                         for arm in ARMS if arm != "none"}}
    return result


def quality_totals(qualities):
    return {
        "observed_trials": len(qualities),
        "tests_passed": sum(entry["passed"] for entry in qualities) if qualities else None,
        "tests_total": sum(entry["total"] for entry in qualities) if qualities else None,
        "serious_errors": sum(entry["serious_errors"] for entry in qualities)
        if qualities and all(entry["serious_errors"] is not None for entry in qualities) else None,
    }


def triple_quality(triples):
    valid = [block for block in triples if all(block[arm]["observation"]["quality"] is not None for arm in ARMS)]
    require(all(len({block[arm]["observation"]["quality"]["total"] for arm in ARMS}) == 1 for block in valid),
            "quality denominator differs within block")
    return {"observed_triples": len(valid), "results": {arm: quality_totals(
        [block[arm]["observation"]["quality"] for block in valid]) for arm in ARMS}}


def summarize(plan, records):
    planned, blocks = validate_plan(plan)
    received, threads = {}, set()
    for record in records:
        validate_record(record)
        trial = record["trial"]
        trial_id = trial["trial_id"]
        require(planned.get(trial_id) == trial and trial_id not in received,
                f"unexpected, mismatched, or duplicate record: {trial_id}")
        for thread_id in set(record["trace"]["thread_ids"]):
            require(thread_id not in threads, "duplicate thread id; sessions not independent")
            threads.add(thread_id)
        received[trial_id] = record
    by_task = defaultdict(list)
    for (task, _), block in sorted(blocks.items()):
        by_task[task].append({arm: received.get(trial_id) for arm, trial_id in block.items()})

    tasks = {}
    for task, task_blocks in sorted(by_task.items()):
        eligible_blocks = [block for block in task_blocks if all(
            block[arm] is not None and eligible(block[arm]) for arm in ARMS)]
        arm_status = {}
        for arm in ARMS:
            statuses = Counter("missing" if block[arm] is None else (
                "completed_unverified" if block[arm]["status"] == "completed" and not eligible(block[arm])
                else block[arm]["status"]) for block in task_blocks)
            arm_status[arm] = dict(sorted(statuses.items()))
        tasks[task] = {
            "planned_triples": len(task_blocks),
            "eligible_triples": len(eligible_blocks),
            "arm_status": arm_status,
            "measured": triple_metrics(eligible_blocks),
            "quality": triple_quality(eligible_blocks),
            "all_observed_quality": {arm: quality_totals([
                block[arm]["observation"]["quality"] for block in task_blocks
                if block[arm] is not None and block[arm]["observation"]["quality"] is not None
            ]) for arm in ARMS},
        }
    return {
        "schema_version": 1,
        "measurement_source": "normalized_records_only",
        "planned_trials": len(planned),
        "collected_trials": len(received),
        "missing_trial_ids": sorted(set(planned) - set(received)),
        "trial_records": [received[trial_id] for trial_id in sorted(received, key=lambda key: planned[key]["order"])],
        "tasks": tasks,
        "note": ("Descriptive matched single-turn solver telemetry; excludes external reviews. "
                 "Null is unknown, not zero. Source indicates whether raw receipts were re-parsed."),
    }


def verify_receipt_paths(root, trial_dir, paths, seen_files):
    # Each record must be its own local file, not an alias to another observation.
    require(not trial_dir.is_symlink() and all(not path.is_symlink() for path in paths),
            f"receipt symlink is not allowed: {trial_dir.name}")
    require(all(path.resolve().is_relative_to(root) for path in paths),
            f"receipt path outside receipt directory: {trial_dir.name}")
    for path in paths:
        if not path.exists():
            continue
        require(path.is_file(), f"receipt is not a regular file: {path.name}")
        info = path.stat()
        identity = (info.st_dev, info.st_ino)
        require(info.st_nlink == 1 and identity not in seen_files,
                f"receipt hardlink or reused file is not allowed: {trial_dir.name}/{path.name}")
        seen_files.add(identity)


def collect_all(plan, receipt_dir):
    """Join preplanned trial descriptors to local receipts; never invoke a solver."""
    planned, _ = validate_plan(plan)
    root = Path(receipt_dir).resolve()
    require(root.is_dir(), "receipt directory does not exist")
    records = []
    unrecorded_traces = []
    seen_files = set()
    for trial_id, trial in planned.items():
        require_codex_host(trial)
        trial_dir = root / trial_id
        paths = (trial_dir / "observation.json", trial_dir / "trace.jsonl")
        verify_receipt_paths(root, trial_dir, paths, seen_files)
        observation_path, trace_path = paths
        if not observation_path.exists():
            if trace_path.exists():
                unrecorded_traces.append(trial_id)
            continue
        observation = read_json(observation_path)
        raw = trace_path.read_bytes() if trace_path.exists() else b""
        records.append(collect({"schema_version": 1, "trial": trial, "observation": observation}, raw))
    report = summarize(plan, records)
    report["measurement_source"] = "raw_codex_jsonl_reparsed"
    report["traces_without_observation"] = sorted(unrecorded_traces)
    return report


def markdown(report):
    lines = ["# Three-arm Codex trial report", "",
             f"Collected {report['collected_trials']}/{report['planned_trials']} trials.",
             f"Measurement source: {report['measurement_source']}.", report["note"], ""]
    def display(value):
        return "—" if value is None else f"{value:.4g}"

    if report["missing_trial_ids"]:
        lines += ["Missing trial IDs: " + ", ".join(report["missing_trial_ids"]), ""]
    if report.get("traces_without_observation"):
        lines += ["Raw traces without observation: " + ", ".join(report["traces_without_observation"]), ""]
    for task, data in report["tasks"].items():
        lines += [f"## {task}", f"Eligible/planned triples: {data['eligible_triples']}/{data['planned_triples']}",
                  "", "| Arm | Trial status counts | Matched tests | Matched serious errors | All graded runs: tests |",
                  "|---|---|---|---|---|"]
        for arm in ARMS:
            quality = data["quality"]["results"][arm]
            overall = data["all_observed_quality"][arm]
            lines.append(f"| {arm} | {json.dumps(data['arm_status'][arm], sort_keys=True)} | "
                         f"{display(quality['tests_passed'])}/{display(quality['tests_total'])} | "
                         f"{display(quality['serious_errors'])} | "
                         f"{display(overall['tests_passed'])}/{display(overall['tests_total'])} "
                         f"(n={overall['observed_trials']}) |")
        lines += ["", "| Metric | Matched triples | None mean | Full mean | Lean mean |",
                  "|---|---:|---:|---:|---:|"]
        for key, metric in data["measured"].items():
            lines.append(f"| {key} | {metric['observed_triples']} | " +
                         " | ".join(display(metric["means"][arm]) for arm in ARMS) + " |")
        lines.append("")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    collector = sub.add_parser("collect", help="read one externally captured CLI trace")
    collector.add_argument("metadata", type=Path)
    collector.add_argument("trace", type=Path)
    summary = sub.add_parser("summarize", help="summarize normalized records (no raw receipt re-check)")
    summary.add_argument("plan", type=Path)
    summary.add_argument("records", nargs="*", type=Path)
    summary.add_argument("--markdown", action="store_true")
    batch = sub.add_parser("collect-all", help="join a plan and per-trial local receipt directories")
    batch.add_argument("plan", type=Path)
    batch.add_argument("receipt_dir", type=Path)
    batch.add_argument("--markdown", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.action == "collect":
            result = collect(read_json(args.metadata), args.trace.read_bytes())
        else:
            result = (collect_all(read_json(args.plan), args.receipt_dir)
                      if args.action == "collect-all" else
                      summarize(read_json(args.plan), [read_json(path) for path in args.records]))
            if args.markdown:
                print(markdown(result))
                return 0
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    except (OSError, ValueError, TypeError) as exc:
        print(f"Telemetry input error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
