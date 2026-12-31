"""Compare three independent issues only when the complete input text is identical."""
from collections import defaultdict
from itertools import combinations

import bootstrap36
import report33
import report34

LABELS = {"all_pass": "三次都对", "mixed": "结果变化", "all_fail": "三次都错", "incomplete": "数据不足"}
STABILITY = ("cell task input_sha256 ordinals statuses transports passes full_passes outcome strict_outcome "
             "full_outcome same_error_locations usage_input usage_cached usage_output usage_reasoning "
             "elapsed_ns same_input_count same_cached_count").split()
REPEATS = report34.REPEATS + ["input_delta", "cached_delta", "elapsed_ns_delta"]


def classify(values):
    if len(values) != 3 or None in values:
        return "incomplete"
    if all(values):
        return "all_pass"
    return "mixed" if any(values) else "all_fail"


def counts(groups, field="outcome"):
    return {k: sum(g[field] == k for g in groups) for k in LABELS}


def _unchanged(values):
    return None if None in values else int(len(set(values)) == 1)


def _difference(left, right, key):
    a, b = left.get(key), right.get(key)
    return None if a is None or b is None else b - a


def _observations(planned, scores):
    """Use the plan as the denominator, keeping unsent and unavailable slots distinct."""
    rows = [scores.get(t.row["ordinal"], {}) for t in planned]
    passes = [r["complete"] if r.get("status") == "ok" else None for r in rows]
    strict = [p if r.get("transport") == "ok" else None for p, r in zip(passes, rows, strict=True)]
    full = [r["full_pass"] if p is not None and r["trace_status"] == "ok" else None
            for p, r in zip(passes, rows, strict=True)]
    readings = {key: [row.get(key) for row in rows] for key in
                ("usage_input", "usage_cached", "usage_output", "usage_reasoning", "elapsed_ns")}
    group = dict(cell=planned[0].row["cell"], task=planned[0].row["task"],
                 input_sha256=planned[0].row["input_sha256"], ordinals=[t.row["ordinal"] for t in planned],
                 statuses=[r.get("status", "unissued") for r in rows],
                 transports=[r.get("transport", "unissued") for r in rows],
                 passes=passes, full_passes=full, outcome=classify(passes), strict_outcome=classify(strict),
                 full_outcome=classify(full), same_input_count=_unchanged(readings["usage_input"]),
                 same_cached_count=_unchanged(readings["usage_cached"]), **readings)
    return group, [r for r in rows if r.get("status") == "ok"]


def compare(trials, scores, diagnoses):
    planned = defaultdict(list)
    for t in trials:
        planned[t.row["cell"], t.row["task"]].append(t)
    indexed = {row["ordinal"]: row for row in scores}
    groups, repeats = [], []
    for batch in planned.values():
        if ([t.row["repeat"] for t in batch] != [1, 2, 3] or len({t.text for t in batch}) != 1
                or len({t.row["input_sha256"] for t in batch}) != 1):
            raise ValueError("三轮计划缺项或提示不一致")
        group, available = _observations(batch, indexed)
        pairs = []
        for left, right in combinations(available, 2):
            pair = report33._pair(left, right)
            pair.update(input_delta=_difference(left, right, "usage_input"),
                        cached_delta=_difference(left, right, "usage_cached"),
                        elapsed_ns_delta=_difference(left, right, "elapsed_ns"))
            pairs.append(pair)
        report34._stability(pairs, diagnoses)
        group["same_error_locations"] = (int(all(p["same_error_locations"] for p in pairs))
                                         if len(available) == 3 else None)
        groups.append(group)
        repeats.extend(pairs)
    return groups, repeats
