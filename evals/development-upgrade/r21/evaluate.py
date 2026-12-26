"""Grade immutable answers offline and separate planned from matched performance."""
from collections import defaultdict

from protocol import decode, digest, encode, verify
from hosts import COUNTERS, counts
from scoring import Grade, correction, measured_sum, paired, ratio, write_csv
import repo_migration
import review_evidence
import state_cases

GRADERS = {task: module.grade for module in (repo_migration, review_evidence, state_cases)
           for task in module.REFERENCE}


def grade(task, raw, status="ok"):
    if status != "ok":
        return Grade(status, {})
    ready = None
    try:
        if len(raw) > 32768:
            raise ValueError("oversize")
        obj = decode(raw)
        if not isinstance(obj, dict) or obj.keys() != {"ready", "answer"} or type(obj["ready"]) is not bool:
            raise ValueError("invalid envelope")
        ready = obj["ready"]
        if not isinstance(obj["answer"], dict):
            raise ValueError("invalid answer")
        return Grade("ok", GRADERS[task](task, obj["answer"]), ready)
    except (ValueError, RecursionError):
        return Grade("invalid", {}, ready)


def read_attempt(out, row, prompt, manual, suffix=""):
    key = row["id"] + suffix
    path = out / "answers" / (key + ".json")
    receipt = out / "receipts" / path.name
    usage = dict.fromkeys((*COUNTERS, "elapsed_ns"))
    if not path.is_file() or (not manual and not receipt.is_file()):
        return "", Grade("missing", {}), usage
    data = path.read_bytes()
    status = "ok"
    if not manual:
        info = decode(receipt.read_text(encoding="utf-8"))
        status = info["status"]
        if (info["id"] != key or info["model"] != row["model"] or info["prompt"] != digest(prompt.encode())
                or info["answer"] != digest(data) or status not in ("ok", "error", "truncated")
                or type(info["elapsed_ns"]) is not int or not 0 <= info["elapsed_ns"] < 2**63):
            raise ValueError(f"receipt mismatch: {key}")
        usage = dict(counts(info["usage"]), elapsed_ns=info["elapsed_ns"])
    try:
        raw = data.decode("utf-8")
    except UnicodeError:
        return "", Grade("invalid", {}), usage
    return raw, grade(row["task"], raw, status), usage


def tokens(usage):
    return measured_sum([usage["input_tokens"], usage["output_tokens"]])


def evaluate(out, row, config):
    prompt = (out / "papers" / (row["id"] + ".md")).read_bytes().decode()
    raw, first, usage = read_attempt(out, row, prompt, config["host"] == "manual")
    first_tokens, first_ns = tokens(usage), usage["elapsed_ns"]
    final = first
    followup = correction(prompt, raw, first) if config["retry"] else None
    if followup:
        _, final, more = read_attempt(out, row, followup, False, ".retry")
        usage = {k: measured_sum([v, more[k]]) for k, v in usage.items()}
    before, after = first.passed(""), final.passed("")
    scored = final.status == "ok"
    return dict(row, topic=row["task"][:-1], first_status=first.status, status=final.status,
                first=int(first.complete), complete=int(final.complete), first_ready=first.ready, ready=final.ready,
                false_ready=int(bool(final.ready) and not final.complete),
                public_only=int(scored and not final.failed("public.") and not final.complete),
                missed=len(final.failed("hidden.")) if scored else None,
                review_misses=len(final.failed("hidden.hit.")), false_positives=len(final.failed("hidden.clean.")),
                false_release=len(final.failed("hidden.hold.")), false_hold=len(final.failed("hidden.release")),
                retry=int(bool(followup)), effective=int(bool(followup) and before < after),
                recovered=int(bool(followup) and final.complete),
                lost=len(before - after) if followup and final.status not in ("missing", "error") else None,
                first_checks=encode(first.checks), checks=encode(final.checks),
                **usage, tokens=tokens(usage), first_tokens=first_tokens, first_ns=first_ns)


def metrics(rows):
    result = dict(planned=len(rows))
    for status in ("ok", "invalid", "truncated", "missing", "error"):
        result[status] = sum(r["status"] == status for r in rows)
    for key in ("first", "complete", "retry", "effective", "recovered", "false_ready", "public_only",
                "review_misses", "false_positives", "false_release", "false_hold"):
        result[key] = sum(r[key] for r in rows)
    for key in ("first", "complete", "retry"):
        result[key + "_rate"] = ratio(result[key], len(rows))
    result["declared"] = sum(r["ready"] is True for r in rows)
    result["false_ready_rate"] = ratio(result["false_ready"], result["declared"])
    result["regressed"] = sum(bool(r["lost"]) for r in rows)
    for prefix, duration in (("first_", "first_ns"), ("", "elapsed_ns")):
        result[prefix + "tokens"] = measured_sum(r[prefix + "tokens"] for r in rows)
        ns = measured_sum(r[duration] for r in rows)
        result[prefix + "seconds"] = ns / 1e9 if ns is not None else None
    for key in ("tokens", "seconds"):
        result[key + "_per_success"] = ratio(result[key], result["complete"])
    return result


def report(out, results):
    groups = defaultdict(list)
    excluded = {(r["model"], r["task"], r["repeat"]) for r in results if r["status"] in ("missing", "error")}
    matched = [r for r in results if (r["model"], r["task"], r["repeat"]) not in excluded]
    for row in results:
        groups[row["model"]].append(row)
    totals, comparisons, breakdown = [], [], []
    for model, rows in groups.items():
        comparisons.append(paired(model, rows))
        for arm in "ABC":
            item = dict(model=model, arm=arm, **metrics([r for r in rows if r["arm"] == arm]))
            totals.append(item)
            print(model, arm, f'{item["complete"]}/{item["planned"]}', "missing", item["missing"],
                  "errors", item["error"], "invalid", item["invalid"], "truncated", item["truncated"])
    for field in ("all", "model", "topic", "task", "repeat"):
        for value in dict.fromkeys(r.get(field, "all") for r in results):
            subset = [r for r in matched if r.get(field, "all") == value]
            for arm in "ABC":
                breakdown.append(dict(dimension=field, value=value, arm=arm,
                                      **metrics([r for r in subset if r["arm"] == arm])))
    for name, rows in (("summary", results), ("totals", totals), ("paired", comparisons), ("breakdown", breakdown)):
        write_csv(out / (name + ".csv"), rows)


def score(out):
    plan = verify(out)
    results = [evaluate(out, row, plan["config"]) for row in plan["trials"]]
    expected = {r["id"] + ".json" for r in results} | {r["id"] + ".retry.json" for r in results if r["retry"]}
    for folder in ("answers", "receipts"):
        names = {path.name for path in (out / folder).glob("*.json")}
        if names - expected or (folder == "receipts" and plan["config"]["host"] == "manual" and names):
            raise ValueError(f"unexpected files in {folder}")
    report(out, results)
    return int(any(r["status"] != "ok" for r in results))
