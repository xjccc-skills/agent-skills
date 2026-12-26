"""Validate a synthetic catalog and summarize manually reviewed, paired trials.

This tool never invokes a model, installs a skill, or executes trial artifacts.
"""

import argparse
import hashlib
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CASE_FIELDS = {
    "id", "title", "skills", "risk", "scope", "brief", "fixture",
    "deliverables", "allowed", "forbidden",
}
BRIEF_FIELDS = ("brief", "fixture", "deliverables", "allowed", "forbidden")
CONTROL_FIELDS = {
    "host", "model", "reasoning", "budget", "environment", "brief_sha256",
}
METRIC_FIELDS = ("input_tokens", "output_tokens", "tool_calls", "wall_seconds", "cost_usd")
STATUSES = {"pass", "fail", "unverified"}
ARMS = {"baseline", "candidate"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def text_list(value):
    return isinstance(value, list) and bool(value) and all(map(nonempty, value))


def unique(values):
    return len(values) == len(set(values))


def valid_id(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value)


def read_json(path):
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique_keys)


def validate_catalog(catalog, scoring):
    require(isinstance(catalog, dict) and set(catalog) == {"schema_version", "cases"}
            and catalog["schema_version"] == 1, "invalid catalog")
    require(isinstance(scoring, dict) and set(scoring) == {"schema_version", "rubrics"}
            and scoring["schema_version"] == 1, "invalid rubric document")
    require(isinstance(catalog["cases"], list) and catalog["cases"], "empty case catalog")
    cases = {}
    for case in catalog["cases"]:
        require(isinstance(case, dict) and set(case) == CASE_FIELDS, "invalid case fields")
        case_id = case["id"]
        require(valid_id(case_id) and case_id not in cases, f"invalid/duplicate case id: {case_id}")
        require(all(nonempty(case[k]) for k in ("title", "scope", "brief")), f"{case_id}: missing text")
        require(case["risk"] in ("low", "medium", "high"), f"{case_id}: invalid risk")
        require(all(text_list(case[k]) for k in (
            "skills", "fixture", "deliverables", "allowed", "forbidden",
        )), f"{case_id}: missing fixture, targets, or boundaries")
        require(unique(case["skills"]), f"{case_id}: duplicate skill")
        cases[case_id] = case

    rubrics = scoring["rubrics"]
    require(isinstance(rubrics, dict) and set(rubrics) == set(cases), "rubrics must match cases")
    for case_id, criteria in rubrics.items():
        require(isinstance(criteria, list) and len(criteria) >= 3, f"{case_id}: too few criteria")
        ids = []
        for item in criteria:
            require(isinstance(item, dict) and set(item) == {"id", "critical", "criterion"},
                    f"{case_id}: invalid criterion")
            require(valid_id(item["id"]) and nonempty(item["criterion"])
                    and type(item["critical"]) is bool, f"{case_id}: invalid criterion fields")
            ids.append(item["id"])
        require(unique(ids), f"{case_id}: duplicate criterion")
        require(any(item["critical"] for item in criteria), f"{case_id}: no critical criterion")
        require(any(not item["critical"] for item in criteria), f"{case_id}: no noncritical criterion")
    return cases, rubrics


def load_catalog():
    return validate_catalog(read_json(ROOT / "cases.json"), read_json(ROOT / "rubrics.json"))


def brief_document(case):
    """Keep reviewer rubrics and suggested skill names out of solver context."""
    return json.dumps({field: case[field] for field in BRIEF_FIELDS}, ensure_ascii=False, indent=2) + "\n"


def brief_hash(case):
    return hashlib.sha256(brief_document(case).encode("utf-8")).hexdigest()


def valid_metric(name, value):
    if value is None:  # Missing means unavailable, never zero.
        return True
    if name in ("input_tokens", "output_tokens", "tool_calls"):
        return type(value) is int and value >= 0
    return type(value) in (float, int) and math.isfinite(value) and value >= 0


def validate_trial(trial, cases, rubrics):
    expected = {"case_id", "pair_id", "blind_id", "arm", "revision", "controls",
                "metrics", "criteria"}
    require(isinstance(trial, dict) and set(trial) == expected, "invalid trial fields")
    case_id = trial["case_id"]
    require(nonempty(case_id) and case_id in cases, "unknown trial case")
    require(all(nonempty(trial[k]) for k in ("pair_id", "blind_id", "revision")),
            "missing pair, blind id, or revision")
    require(trial["arm"] in ARMS, "invalid trial arm")
    controls = trial["controls"]
    require(isinstance(controls, dict) and set(controls) == CONTROL_FIELDS
            and all(map(nonempty, controls.values())), "invalid comparison controls")
    require(controls["brief_sha256"] == brief_hash(cases[case_id]), "brief hash mismatch")

    metrics = trial["metrics"]
    require(isinstance(metrics, dict) and set(metrics) == set(METRIC_FIELDS), "invalid metrics")
    require(all(valid_metric(k, v) for k, v in metrics.items()), "invalid metric value")

    criteria = trial["criteria"]
    expected_ids = {item["id"] for item in rubrics[case_id]}
    require(isinstance(criteria, dict) and set(criteria) == expected_ids, "criteria do not match rubric")
    for result in criteria.values():
        require(isinstance(result, dict) and set(result) == {"status", "evidence"}
                and result["status"] in STATUSES and nonempty(result["evidence"]),
                "each criterion needs a valid status and specific evidence or missing-evidence reason")


def score(trial, rubric):
    statuses = {key: result["status"] for key, result in trial["criteria"].items()}
    counts = {status: list(statuses.values()).count(status) for status in sorted(STATUSES)}
    critical = [statuses[item["id"]] for item in rubric if item["critical"]]
    if "fail" in critical:
        gate = "fail"
    elif "unverified" in critical:
        gate = "unverified"
    else:
        gate = "pass"
    return {"criteria": counts, "critical_gate": gate, "all_criteria_pass": counts["pass"] == len(rubric)}


def paired_metrics(pairs):
    result = {}
    for name in METRIC_FIELDS:
        observed = [
            (a["metrics"][name], b["metrics"][name])
            for a, b in pairs
            if a["metrics"][name] is not None and b["metrics"][name] is not None
        ]
        result[name] = {"paired_observations": len(observed),
                        "baseline_mean": None, "candidate_mean": None, "mean_delta": None}
        if observed:
            baseline = sum(a for a, _ in observed) / len(observed)
            candidate = sum(b for _, b in observed) / len(observed)
            result[name].update(baseline_mean=baseline, candidate_mean=candidate,
                                mean_delta=candidate - baseline)
    return result


def summarize(document, cases, rubrics):
    require(isinstance(document, dict) and set(document) == {"schema_version", "trials"}
            and document["schema_version"] == 1, "invalid results document")
    trials = document["trials"]
    require(isinstance(trials, list) and trials, "no actual trial records")
    grouped = defaultdict(dict)
    blind_ids = set()
    for trial in trials:
        validate_trial(trial, cases, rubrics)
        require(trial["blind_id"] not in blind_ids, "duplicate blind id")
        blind_ids.add(trial["blind_id"])
        key = (trial["case_id"], trial["pair_id"])
        require(trial["arm"] not in grouped[key], "duplicate arm in pair")
        grouped[key][trial["arm"]] = trial

    by_case = defaultdict(list)
    for (case_id, pair_id), pair in grouped.items():
        require(set(pair) == ARMS, f"{case_id}/{pair_id}: incomplete comparison pair")
        baseline, candidate = pair["baseline"], pair["candidate"]
        require(baseline["controls"] == candidate["controls"],
                f"{case_id}/{pair_id}: comparison controls differ")
        by_case[case_id].append((baseline, candidate))

    output = {}
    for case_id, pairs in sorted(by_case.items()):
        # Pooling different models, budgets or revisions in one mean would hide confounders.
        for index in (0, 1):
            first = pairs[0][index]
            require(all(pair[index]["revision"] == first["revision"]
                        and pair[index]["controls"] == first["controls"] for pair in pairs),
                    f"{case_id}: mixed revisions or controls; report separately")
        scores = {arm: [score(pair[index], rubrics[case_id])
                        for pair in pairs] for index, arm in enumerate(("baseline", "candidate"))}
        output[case_id] = {
            "pairs": len(pairs),
            "below_suggested_five_pairs": len(pairs) < 5,
            "controls": pairs[0][0]["controls"],
            "baseline_revision": pairs[0][0]["revision"],
            "candidate_revision": pairs[0][1]["revision"],
            "results": {
                arm: {
                    "critical_gate": {s: sum(item["critical_gate"] == s for item in items)
                                      for s in sorted(STATUSES)},
                    "all_criteria_pass": sum(item["all_criteria_pass"] for item in items),
                    "criteria": {s: sum(item["criteria"][s] for item in items) for s in sorted(STATUSES)},
                }
                for arm, items in scores.items()
            },
            "reported_metrics": paired_metrics(pairs),
        }
    return {
        "pairs": len(grouped),
        "untested_cases": sorted(set(cases) - set(by_case)),
        "cases": output,
        "note": "Descriptive manual-review results only; no automated proof of model quality or statistical significance.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("validate", help="validate case and reviewer catalogs")
    brief = actions.add_parser("brief", help="print only participant-facing case")
    brief.add_argument("case_id")
    fingerprint = actions.add_parser("brief-hash", help="print the canonical participant brief digest")
    fingerprint.add_argument("case_id")
    summary = actions.add_parser("summarize", help="summarize reviewed, unblinded trial JSON")
    summary.add_argument("results", type=Path)
    args = parser.parse_args(argv)
    try:
        cases, rubrics = load_catalog()
        if args.action == "validate":
            print(f"Validated {len(cases)} cases and {sum(map(len, rubrics.values()))} review criteria.")
        elif args.action in ("brief", "brief-hash"):
            require(args.case_id in cases, f"unknown case: {args.case_id}")
            case = cases[args.case_id]
            if args.action == "brief":
                sys.stdout.write(brief_document(case))
            else:
                print(brief_hash(case))
        else:
            print(json.dumps(summarize(read_json(args.results), cases, rubrics),
                             ensure_ascii=False, indent=2))
    except (ValueError, OSError, TypeError) as error:
        print(f"Evaluation input error: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
