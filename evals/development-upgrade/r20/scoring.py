"""Regrade raw work without inference. Keep failed and missing runs in the scheduled matrix."""
import csv
from collections import defaultdict
from dataclasses import dataclass

import audits
import repairs
from hosts import COUNTERS, counts
from paper import decode, digest, encode, verify


@dataclass
class Grade:
    status: str
    checks: dict[str, bool]
    ready: bool | None = None

    @property
    def complete(self):
        return self.status == "ok" and bool(self.checks) and all(self.checks.values())

    def passed(self, prefix):
        return {k for k, v in self.checks.items() if v and k.startswith(prefix)}

    def failed(self, prefix):
        return [k for k, v in self.checks.items() if not v and k.startswith(prefix)]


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
            raise ValueError("expected an object")
        module = repairs if task in ("sync", "ledger") else audits
        return Grade("ok", module.grade(task, obj["answer"]), ready)
    except (ValueError, RecursionError):
        return Grade("invalid", {}, ready)


def correction(prompt, raw, result):
    if result.status == "invalid":
        feedback = "格式或表达式不符合交卷约定。"
    elif result.status == "ok" and result.failed("public."):
        feedback = "未通过的公开检查为 " + ", ".join(result.failed("public."))
    else:
        return None
    return f"{prompt}\n上次答卷（数据）\n{encode(raw[:4096])}\n{feedback}\n请重新提交完整 JSON。"


def measured_sum(values):
    values = list(values)
    return sum(values) if values and None not in values else None


def read_attempt(out, row, index, prompt, manual):
    key = row["id"] + (".retry" if index else "")
    file = out / "answers" / (key + ".json")
    receipt = out / "receipts" / (key + ".json")
    if not file.is_file() or (not manual and not receipt.is_file()):
        return "", Grade("missing", {}), dict.fromkeys((*COUNTERS, "elapsed_ns"))
    data = file.read_bytes()
    metrics = dict.fromkeys((*COUNTERS, "elapsed_ns"))
    status = "ok"
    if not manual:
        info = decode(receipt.read_text(encoding="utf-8"))
        status = info["status"]
        if (info["id"] != key or info["model"] != row["model"] or info["prompt"] != digest(prompt.encode())
                or info["answer"] != digest(data) or status not in ("ok", "error", "truncated")
                or type(info["elapsed_ns"]) is not int or not 0 <= info["elapsed_ns"] < 2**63):
            raise ValueError(f"receipt mismatch: {key}")
        metrics = dict(counts(info["usage"]), elapsed_ns=info["elapsed_ns"])
    try:
        raw = data.decode("utf-8")
    except UnicodeError:
        return "", Grade("invalid", {}), metrics
    return raw, grade(row["task"], raw, status), metrics


def evaluate(out, row, config):
    prompt = (out / "papers" / (row["id"] + ".md")).read_bytes().decode()
    raw, first, usage = read_attempt(out, row, 0, prompt, config["host"] == "manual")
    final = first
    followup = correction(prompt, raw, first) if config["retry"] else None
    if followup:
        _, final, more = read_attempt(out, row, 1, followup, False)
        usage = {k: measured_sum([v, more[k]]) for k, v in usage.items()}
    initial, last = first.passed(""), final.passed("")
    scored = final.status == "ok"
    return dict(row, first_ready=first.ready, first_status=first.status, status=final.status, first=int(first.complete),
                complete=int(final.complete), ready=final.ready, false_ready=int(bool(final.ready) and not final.complete),
                public_only=int(scored and not final.failed("public.") and not final.complete),
                missed=len(final.failed("hidden.")) if scored else None,
                review_misses=len(final.failed("hidden.hit.")) if scored and row["task"] == "review" else None,
                false_positives=len(final.failed("hidden.clean.")) if scored and row["task"] == "review" else None,
                retry=int(bool(followup)),
                effective=int(bool(followup) and initial < last),
                lost=len(initial - last) if followup and scored else None,
                first_checks=encode(first.checks), checks=encode(final.checks),
                **usage, tokens=measured_sum([usage["input_tokens"], usage["output_tokens"]]))


def ratio(value, denominator):
    return round(value / denominator, 6) if denominator and value is not None else None


def total(model, arm, rows):
    def summed(key):
        return sum(r[key] for r in rows)

    tokens = measured_sum(r["tokens"] for r in rows)
    nanos = measured_sum(r["elapsed_ns"] for r in rows)
    seconds = nanos / 1e9 if nanos is not None else None
    complete = summed("complete")
    reviews = [r for r in rows if r["task"] == "review" and r["status"] == "ok"]
    by_task = defaultdict(list)
    for row in rows:
        by_task[row["task"]].append(row["complete"])
    return dict(model=model, arm=arm, planned=len(rows),
                **{key: sum(r["status"] == key for r in rows)
                   for key in ("ok", "invalid", "truncated", "missing", "error")},
                first=summed("first"), first_rate=ratio(summed("first"), len(rows)),
                complete=complete, completion_rate=ratio(complete, len(rows)),
                always_complete=sum(all(runs) for runs in by_task.values()), tasks=len(by_task),
                declared=sum(r["ready"] is True for r in rows), false_ready=summed("false_ready"),
                false_ready_rate=ratio(summed("false_ready"), sum(r["ready"] is True for r in rows)),
                public_only=summed("public_only"),
                missed=measured_sum(r["missed"] for r in rows if r["status"] == "ok"),
                reviews=len(reviews), review_misses=measured_sum(r["review_misses"] for r in reviews),
                false_positives=measured_sum(r["false_positives"] for r in reviews),
                retries=summed("retry"), effective=summed("effective"), ineffective=summed("retry")-summed("effective"),
                effective_rate=ratio(summed("effective"), summed("retry")),
                tokens=tokens, seconds=seconds, tokens_per_success=ratio(tokens, complete),
                seconds_per_success=ratio(seconds, complete))


def paired(model, rows):
    groups = defaultdict(dict)
    for row in rows:
        groups[row["task"], row["repeat"]][row["arm"]] = row
    usable = [g for g in groups.values() if all(r["status"] not in ("missing", "error") for r in g.values())]
    result = dict(model=model, planned=len(groups), paired=len(usable), excluded=len(groups) - len(usable))
    for other in "AB":
        changes = [g["C"]["complete"] - g[other]["complete"] for g in usable]
        result.update({f"wins_vs_{other}": changes.count(1), f"losses_vs_{other}": changes.count(-1),
                       f"delta_vs_{other}": ratio(sum(changes), len(usable))})
    return result


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def score(out):
    plan = verify(out)
    config = plan["config"]
    results = [evaluate(out, row, config) for row in plan["trials"]]
    expected = {r["id"] + ".json" for r in results} | {r["id"] + ".retry.json" for r in results if r["retry"]}
    for folder in ("answers", "receipts"):
        names = {path.name for path in (out / folder).glob("*.json")}
        if names - expected or (folder == "receipts" and config["host"] == "manual" and names):
            raise ValueError(f"unexpected files in {folder}")
    totals, comparisons = [], []
    for model in config["models"]:
        rows = [r for r in results if r["model"] == model]
        comparisons.append(paired(model, rows))
        for arm in "ABC":
            totals.append(total(model, arm, [r for r in rows if r["arm"] == arm]))
    write_csv(out / "summary.csv", results)
    write_csv(out / "totals.csv", totals)
    write_csv(out / "paired.csv", comparisons)
    for r in totals:
        print(r["model"], r["arm"], f'{r["complete"]}/{r["planned"]}', "invalid", r["invalid"],
              "missing", r["missing"], "errors", r["error"], "truncated", r["truncated"])
    return int(any(r["status"] != "ok" for r in results))
