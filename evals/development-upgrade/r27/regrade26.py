"""Rescore sealed R26 papers without running a host, rewriting replies or changing retries."""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile
from zlib import error as CompressionError

from bootstrap27 import HERE
from regrade25 import MAX_TOTAL, ROOT, stage_batch, trusted_tree as historical_tree

BASE_HASH = "34012c78bdceed6b59baaf8bb4c4ff1d88342dc34c2bcfa70037edf51bc034bc"
# Independent record roots and archive digests from the original R26 records.csv.
PUBLISHED = {
    "sample": ("74df0194aa93c2f06df46ea605ded76e9b5176131da5d16c8b1c3fb8d84a2656",
               "adfee6ae5e0393799d21a41db32d844603e64d53b2cdb759e2e55e158ae62534"),
    "new": ("32b26e6972280b1baa420352d8c1d175bd30f2512de9da14b27f612252fade95",
            "4328a8b244155804fbdb489952fa312b6db17aea9c31d24e191590aa2062b7ec"),
    "prior": ("037fbbd726cc9ee33dae7192bcdd1ed0c85015e6ce055126654cabdcdbea7799",
              "443c714e76b75a65b853d45cf4f50523b48e9899a19870c939724f687542efd5"),
    "contribution": ("9ea5ccdffa27efca515270c6f705678a0d4642e86704287e9266ad1909545a7e",
                     "787b655e50cd3a67751491d59ba2451618f94cc3aebdc17fafe1bddc805ff1a9"),
}
OUTPUTS = ("comparison.csv", "R26-regrade.csv", "REPORT.md")


def trusted_tree(root):
    """Restore the R26 C inputs over the historical R20–26 evaluator copy."""
    historical_tree(root)
    code = root / HERE.relative_to(ROOT)
    code.mkdir()
    for filename in ("bootstrap27.py", "regrade26.py", "grading27.py"):
        shutil.copyfile(HERE / filename, code / filename)
    checker = Path("development-delivery/skills/development-delivery/scripts/constraint_check.py")
    (root / checker).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / checker, root / checker)
    baseline = HERE / "baseline"
    manifest = (baseline / "manifest.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != BASE_HASH:
        raise ValueError("changed R26 manifest")
    for name, entry in json.loads(manifest)["files"].items():
        data = (baseline / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("changed R26 guide")
        (root / entry["source"]).write_bytes(data)
    return code


def compare(row, book, paper, reader):
    import grading26
    import grading27
    from materials26 import PROBES
    from paper import decode, encode
    from trials26 import trial

    attempts = {}

    def read(trial_row, phase, material):
        attempts[phase] = reader.read(trial_row, phase, material)
        return attempts[phase]

    # Only R26 decides whether a retry was earned and which material it saw.
    old = trial(book, row, paper, read)
    if reader.manual and old["status"] == "missing":
        raise ValueError("incomplete manual batch")
    task = row["task"]
    grader = grading26 if task in PROBES else grading27
    first_reply, pages = attempts["first"]
    first, first_issue = grader.assess(task, first_reply, book, pages)
    last_reply, reads = attempts.get("retry", attempts["first"])
    if "retry" in attempts:
        final, issue = grader.assess(task, last_reply, book, reads)
    else:
        final, issue = first, first_issue
    misses = extras = None
    if "review" in task and final.status == "ok":
        misses, extras = grader.review_errors(task, decode(last_reply.raw)["answer"])
    keys = ("id", "model", "task", "repeat", "arm", "mode", "first_sent", "retry",
            "first_input_tokens", "first_output_tokens", "first_tokens", "retry_input_tokens",
            "retry_output_tokens", "retry_tokens", "tokens", "cached_input_tokens", "partial_tokens")
    return dict({k: old[k] for k in keys}, r26_first=old["first"], r27_first=int(first.complete),
                r26_complete=old["complete"], r27_complete=int(final.complete),
                r26_first_status=old["first_status"], r27_first_status=first.status,
                r26_status=old["status"], r27_status=final.status,
                r26_first_issue=old["first_issue"], r27_first_issue=first_issue,
                r26_issue=old["issue"], r27_issue=issue,
                r26_first_failures=old["first_failures"], r27_first_failures=encode(first.failed("")),
                r26_last_failures=old["last_failures"], r27_last_failures=encode(final.failed("")),
                r26_review_misses=old["review_misses"] if old["review_scored"] else None,
                r26_false_positives=old["false_positives"] if old["review_scored"] else None,
                r27_review_misses=misses, r27_false_positives=extras)


def total(key, items):
    """No calls cost zero. Unmeasured calls make the sum unknown."""
    values = [item[key] for item in items]
    return None if None in values else sum(values)


def aggregate(rows):
    """Exclude private IDs, model names, answers, configuration and paths."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["batch"], row["mode"], row["arm"]].append(row)
    for (batch, mode, arm), group in groups.items():
        retries = [r for r in group if r["retry"]]
        limit = [r for r in group if r["r27_first_issue"] == "ast_limit"]
        stats = dict(batch=batch, mode=mode, arm=arm, trials=len(group),
                     unknown_token_trials=sum(r["tokens"] is None for r in group))
        for key in ("first_sent", "r26_first", "r27_first", "r26_complete", "r27_complete", "retry",
                    "first_input_tokens", "first_output_tokens", "first_tokens", "cached_input_tokens", "tokens"):
            stats[key] = total(key, group)
        for key in ("retry_input_tokens", "retry_output_tokens", "retry_tokens"):
            stats[key] = total(key, retries)
        for version in ("r26", "r27"):
            reviews = [r for r in group if r[version + "_review_misses"] is not None]
            stats[version + "_review_scored"] = len(reviews)
            for field in ("review_misses", "false_positives"):
                key = f"{version}_{field}"
                stats[key] = total(key, reviews) if reviews else None
        yield dict(stats, ast_limit=len(limit), ast_retry_tokens=total("retry_tokens", [r for r in limit if r["retry"]]),
                   changed_first=sum(r["r26_first"] != r["r27_first"] for r in group),
                   changed_final=sum(r["r26_complete"] != r["r27_complete"] for r in group))


def write_csv(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def evaluate(pins):
    from materials26 import verify
    from receipts26 import Replay
    from records23 import check_seal

    rows = []
    lines = ["# R26 原答离线复评", "",
             "按原批次的试卷、读页和实际返工顺序评分。沿用 R26 预检规则。未请求模型，也未重新生成答案。",
             "分母排除快速模式引用卷，保留缺卷。Token 只来自原回执，缺失计量留空，不把缓存重复计入总量。",
             "unknown_token_trials 统计用量不全的卷数。ast_retry_tokens 是首答超限后的实际返工用量。",
             "主试验、贡献专项和读页预检分别解释。逐卷结果见私有 comparison.csv，分组统计见 R26-regrade.csv。", ""]
    for name, expected in pins.items():
        batch = Path(name).resolve()
        plan, book, papers = verify(batch)
        seal = check_seal(batch, plan, expected)
        if {p.stem for p in (batch / "papers").iterdir()} != set(papers):
            raise ValueError("unexpected paper")
        reader = Replay(batch, plan, book)
        results = []
        for row in plan["trials"]:
            key = row["id"]
            if row["reuse_of"]:
                if key in reader.issued:
                    raise ValueError("dispatch on a reused trial")
                continue
            results.append(dict(batch=name, **compare(row, book, papers[key], reader)))
        reader.done()
        rows.extend(results)
        n = len(results)
        lines.extend([f'## {name} · {plan["config"]["study"]}', "",
                      f'记录根 `{seal["root"]}`。' + ("已核对指定根。" if expected else "仅核对包内清单。"), "",
                      f'独立卷 {n}，引用卷 {len(plan["trials"])-n}，实际返工 {sum(r["retry"] for r in results)} 次。',
                      f'首答超出语法树节点限制 {sum(r["r27_first_issue"] == "ast_limit" for r in results)} 卷。', "",
                      "| 规则 | 首答通过 | 末答通过 |", "|---|---:|---:|"])
        for v in ("r26", "r27"):
            initial = sum(r[v + "_first"] for r in results)
            final = sum(r[v + "_complete"] for r in results)
            lines.append(f"| {v.upper()} | {initial}/{n} | {final}/{n} |")
        lines.append("")
    write_csv(Path("comparison.csv"), rows)
    write_csv(Path("R26-regrade.csv"), list(aggregate(rows)))
    Path("REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def stage_published(source, work):
    if source.is_symlink() or not source.is_dir():
        raise ValueError("expected the directory containing the four original archives")
    pins = {}
    for name, (root, digest) in PUBLISHED.items():
        path = source / (name + ".zip")
        if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_TOTAL:
            raise ValueError(f"missing or invalid {name} ZIP")
        # Validate and unpack the same bytes, independently of later changes to the source.
        snapshot = work / (name + ".zip")
        with path.open("rb") as stream, snapshot.open("xb") as dest:
            shutil.copyfileobj(stream, dest)
        with snapshot.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise ValueError(f"unexpected {name} ZIP digest")
        stage_batch(snapshot, work / name)
        snapshot.unlink()
        pins[name] = root
    return pins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("source", nargs="?", type=Path, help="sealed R26 directory or pack ZIP")
    inputs.add_argument("--published-dir", type=Path, help="directory containing all four original R26 development ZIPs")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expect-root", help="independently saved root for a single batch")
    args = parser.parse_args()
    out = args.out.resolve()
    if (out.exists() or args.out.is_symlink() or out.is_relative_to(ROOT)
            or out.is_relative_to((args.source or args.published_dir).resolve())):
        parser.error("choose a new directory outside the repository and the input")
    if args.expect_root is not None and (args.published_dir or not re.fullmatch("[0-9a-f]{64}", args.expect_root)):
        parser.error("provide a valid --expect-root only for a single batch")
    try:
        with TemporaryDirectory() as temp:
            work = Path(temp)
            if args.source:
                stage_batch(args.source, work / "single")
                pins = {"single": args.expect_root}
            else:
                pins = stage_published(args.published_dir, work)
            code = trusted_tree(work / "code")
            worker = ("import sys,json; sys.path.insert(0,sys.argv[1]); "
                      "from regrade26 import evaluate; evaluate(json.loads(sys.argv[2]))")
            result = subprocess.run([sys.executable, "-I", "-B", "-c", worker, str(code), json.dumps(pins)],
                                    cwd=work, capture_output=True, text=True)
            if result.returncode:
                raise ValueError(result.stderr.splitlines()[-1] if result.stderr else "incomplete replay")
            out.mkdir(parents=True)
            for filename in OUTPUTS:
                shutil.copyfile(work / filename, out / filename)
    except (BadZipFile, CompressionError, EOFError, OSError, ValueError, NotImplementedError) as exc:
        parser.error(str(exc))
    print(out / "REPORT.md")


if __name__ == "__main__":
    main()
