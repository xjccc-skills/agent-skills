"""R22 scores. Preserve strict whole submissions and expose distinct failure reasons."""
from collections import defaultdict

from booklet import RECHECK, ROOT, decode, digest, encode, topic, verify
from evaluate import report, tokens
from hosts import COUNTERS, counts
from scoring import Grade, correction, measured_sum, ratio, write_csv
from digest22 import render
import handoff22
import review22
import selection
import state22

GRADERS = {task: module.grade for module in (handoff22, review22, state22, selection)
           for task in module.REFERENCE}
PARTS = {
    "diagnosis": ("public.diagnosis",),
    "repair": ("public.repair.", "hidden.repair."),
    "evidence": ("hidden.evidence.",),
    "detection": ("hidden.hit.", "hidden.clean."),
    "history": ("hidden.history",),
    "interaction": ("hidden.joint",),
    "decision": ("hidden.hold.", "hidden.release", "hidden.verdict", "hidden.state."),
    "selection": ("hidden.required.", "hidden.unneeded."),
}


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
        checks = GRADERS[task](task, obj["answer"])
    except (ValueError, RecursionError):
        return Grade("invalid", {}, ready)
    return Grade("ok", checks, ready)


def pinned_recheck(plan):
    if not plan["config"]["retry"]:
        return None
    data = RECHECK.read_bytes()
    if digest(data) != plan["sources"][RECHECK.relative_to(ROOT).as_posix()]:
        raise ValueError("retry guide changed")
    return data.decode().strip()


def followup(row, prompt, raw, result, recheck):
    retry_prompt = correction(prompt, raw, result)
    if (retry_prompt and row["arm"] == "C" and topic(row["task"]) in ("money", "async", "db", "repo")):
        return retry_prompt + "\n\n" + recheck, RECHECK.relative_to(ROOT).as_posix()
    return retry_prompt, None


def read_attempt(out, row, prompt, manual=False, suffix=""):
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


def parts(result):
    values = {}
    for part, prefixes in PARTS.items():
        checks = [v for k, v in result.checks.items() if k.startswith(prefixes)]
        values[part] = int(all(checks)) if checks else None
    return values


def evaluate(out, row, config, recheck):
    prompt = (out / "papers" / (row["id"] + ".md")).read_bytes().decode()
    raw, first, usage = read_attempt(out, row, prompt, config["host"] == "manual")
    first_tokens, first_ns = tokens(usage), usage["elapsed_ns"]
    final = first
    retry, extra = followup(row, prompt, raw, first, recheck) if config["retry"] else (None, None)
    if retry:
        _, final, more = read_attempt(out, row, retry, suffix=".retry")
        usage = {k: measured_sum([v, more[k]]) for k, v in usage.items()}
    before, after = first.passed(""), final.passed("")
    scored = final.status == "ok"
    public_ok = bool(final.passed("public.")) and not final.failed("public.")
    return dict(row, topic=topic(row["task"]), first_status=first.status, status=final.status,
                first=int(first.complete), complete=int(final.complete), first_ready=first.ready, ready=final.ready,
                false_ready=int(bool(final.ready) and not final.complete),
                public_only=int(public_ok and not final.complete),
                missed=len(final.failed("hidden.")) if scored else None,
                review_misses=len(final.failed("hidden.hit.")), false_positives=len(final.failed("hidden.clean.")),
                false_release=len(final.failed("hidden.hold.")), false_hold=len(final.failed("hidden.release")),
                omitted_pages=len(final.failed("hidden.required.")), extra_pages=len(final.failed("hidden.unneeded.")),
                retry=int(bool(retry)), retry_guide=extra, effective=int(bool(retry) and before < after),
                recovered=int(bool(retry) and final.complete),
                lost=len(before - after) if retry and final.status not in ("missing", "error") else None,
                **{"first_" + k: v for k, v in parts(first).items()}, **parts(final),
                first_checks=encode(first.checks), checks=encode(final.checks),
                **usage, tokens=tokens(usage), first_tokens=first_tokens, first_ns=first_ns)


def components(results):
    excluded = {(r["model"], r["task"], r["repeat"]) for r in results if r["status"] in ("missing", "error")}
    groups = defaultdict(list)
    for r in results:
        for dim in ("all", "model", "topic", "task"):
            rows = groups[dim, r.get(dim, "all"), r["arm"]]
            if (r["model"], r["task"], r["repeat"]) not in excluded:
                rows.append(r)
    for (dim, value, arm), rows in groups.items():
        item = dict(dimension=dim, value=value, arm=arm, matched=len(rows))
        for key in ("complete", "false_ready", "omitted_pages", "extra_pages", "false_release", "false_hold"):
            item[key] = sum(r[key] for r in rows)
        for name in PARTS:
            for col in ("first_" + name, name):
                known = [r[col] for r in rows if r[col] is not None]
                item[col + "_n"] = len(known)
                item[col] = sum(known)
                item[col + "_rate"] = ratio(sum(known), len(known))
        yield item


def score(out):
    plan = verify(out)
    recheck = pinned_recheck(plan)
    results = [evaluate(out, row, plan["config"], recheck) for row in plan["trials"]]
    expected = {r["id"] + ".json" for r in results} | {r["id"] + ".retry.json" for r in results if r["retry"]}
    for folder in ("answers", "receipts"):
        names = {path.name for path in (out / folder).glob("*.json")}
        if names - expected or (folder == "receipts" and plan["config"]["host"] == "manual" and names):
            raise ValueError(f"unexpected files in {folder}")
    report(out, results)
    breakdown = list(components(results))
    write_csv(out / "components.csv", breakdown)
    render(out, plan, results, breakdown)
    return int(any(r["status"] != "ok" for r in results))
