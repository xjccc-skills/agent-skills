"""Three-arm design trials. Only run and resume send prompts to a model."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import math
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time

from compare_report import write_report
import dispatch_guard
import model_hosts
import field_cases
import new_cases
import visual_review
from page_checks import instructions
from render_page import document, format_issue, render
from trial import (ABLATIONS, ALL_CASES, ARMS, CASES, CATALOG, D5, D5_FULL, D6, D6_FULL, D7,
                   D7_SUITES, FROZEN_SUITES, HERE, LIGHT, LITE, PAPER_SUITES, RISKS, ROOT, SCORER,
                   SETS, SUITE, components, paper, role_savings, routed_guide, select_cases)

HOSTS = ("codex", "ollama", "command")
CHANNELS = ("chrome", "chromium")
ORDERS = ("ABC", "BCA", "CAB", "ACB", "CBA", "BAC")
DEMO = "demo-fixtures"
ARCHIVES = {"D4.1": "d4-reference.json", "D5.1": "d5-reference.json", "D6.1": "d6-reference.json",
            "D7.1": "d7-reference.json"}
REFERENCES = {"D2": "d2-reference.json", "D3": "d3-reference.json"}
FILES = ("trial.py", "bench.py", "model_hosts.py", "page_checks.py", "render_page.py",
         "compare_report.py", "visual_review.py", "dispatch_guard.py",
         "new_cases.py", "new_checks.py", "new_fixtures.py", "recheck_delta.py", "dom_checks.py",
         "field_cases.py", "field_checks.py", "field_fixtures.py", "visual_d7.py")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def publish(path, data):
    if isinstance(data, dict):
        data = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    temporary = path.with_suffix(".part")
    temporary.write_bytes(data)
    temporary.replace(path)


def fixture(case):
    if case in field_cases.GUIDES:
        from field_fixtures import fixture as example
        return example(case)
    if case in new_cases.GUIDES:
        from new_fixtures import fixture as example
        return example(case)
    return (HERE / "fixtures" / f"{case}.html").read_text(encoding="utf-8")


def preflight(channel):
    probe = render(channel, "album", fixture("album"))
    if "checks" not in probe or not all(probe["checks"].values()):
        failed = [name for name, passed in probe.get("checks", {}).items() if not passed]
        raise RuntimeError(f"相册样例预检失败，请检查浏览器与字体。未通过项 {failed}")
    return probe["version"]


def environment(host, program, models, effort, excluded=()):
    if host == "command":
        if not models or not program or not program.is_file() or not os.access(program, os.X_OK):
            raise ValueError("command 需要 --models 和可信的可执行 --program")
        with program.open("rb") as stream:
            fingerprint = hashlib.file_digest(stream, "sha256").hexdigest()
        return models, dict(program=str(program.resolve()), sha256=fingerprint)
    if program:
        raise ValueError("仅 command 可指定 --program")
    levels = {}
    version, catalog = model_hosts.catalog(host, levels=levels)
    if excluded and (models or not set(excluded).issubset(catalog)):
        raise ValueError("--exclude 仅搭配 --all 使用，请核对需要排除的目录型号")
    selected = models or sorted(catalog.keys() - set(excluded))
    if not selected or not set(selected).issubset(catalog):
        raise ValueError("目录为空或型号不在可用清单，请先用 list 核对")
    model_hosts.check_effort(selected, effort, levels)
    return selected, dict(version=version, digests={name: catalog[name] for name in selected})


def validate(config):
    host = config["host"]
    if host not in (*HOSTS, "demo") or config["browser"] not in CHANNELS:
        raise ValueError("未知宿主或浏览器")
    for key in ("repeats", "timeout"):
        if type(config[key]) is not int or config[key] < 1:
            raise ValueError(f"{key} 应为正整数")
    for key in ("tasks", "models"):
        names = config[key]
        if (not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names)
                or len(names) != len(set(names))):
            raise ValueError(f"{key} 不能为空或重复")
    if not set(config["tasks"]).issubset(CATALOG):
        raise ValueError("题目未知")
    for name in config["models"]:
        model_hosts.validate_model(name)
    if config["effort"] is not None and (host != "codex" or not isinstance(config["effort"], str)
                                         or not config["effort"].isalnum()):
        raise ValueError("只有 Codex 可指定 --effort，使用客户端支持的档位")


def prompt(case, arm, suite=SUITE):
    contract = ("\n" + instructions(case) +
                "\n交卷前自行核对控件标记和完整操作路径。只返回一个从 <html> 到 </html> 的完整文档，"
                "可含 doctype。不要添加说明。\n")
    return paper(case, arm, suite) + contract.encode()


def build_plan(config, seed, *, suite=SUITE, recheck=False, previous=None):
    validate(config)
    if recheck:
        # Only frozen digests are reused, never the old programs.
        scorer = previous.get("scorer") if previous else None
        if scorer in ARCHIVES:
            archive = json.loads((HERE / ARCHIVES[scorer]).read_bytes())
            if archive["scorer"] != scorer or suite not in archive["suites"]:
                raise ValueError("原题与冻结评分版本不符")
            reference = archive["suites"][suite]
            sources = archive["sources"]
            # The user's CLI patch changes only this generator source. Never trust arbitrary hashes.
            if (scorer == "D4.1" and isinstance(previous.get("sources"), dict)
                    and previous["sources"].get("model_hosts.py") == archive["cli_0178_sha256"]):
                sources["model_hosts.py"] = archive["cli_0178_sha256"]
        elif scorer is None and suite in REFERENCES:
            reference = json.loads((HERE / REFERENCES[suite]).read_bytes())
            sources = reference["sources"]
        else:
            raise ValueError("原卷未匹配冻结评分版本")
        papers = reference["papers"]
        if not set(config["tasks"]).issubset(papers):
            raise ValueError("题目不属于冻结版本")
        materials = {case: reference["materials"][case] for case in config["tasks"]}
    else:
        sources = {name: digest((HERE / name).read_bytes()) for name in FILES}
        papers, materials = {}, {}
        for case in config["tasks"]:
            payloads = {arm: prompt(case, arm, suite) for arm in ARMS}
            papers[case] = {arm: digest(data) for arm, data in payloads.items()}
            info = dict(guide=CATALOG[case], extra_bytes=len(payloads["C"]) - len(payloads["B"]))
            if suite in D7_SUITES:
                info.update(guide=routed_guide(case) if "guide" in components(case, "C", suite) else None,
                            risk=RISKS.get(case), parts={a: list(components(case, a, suite)) for a in ARMS},
                            prompt_bytes={a: len(payloads[a]) for a in ARMS})
            elif suite in ABLATIONS:
                info["entry_bytes"] = len(payloads["A"]) - len(payloads["B"])
                info["guide_bytes"] = len(payloads["C"]) - len(payloads["A"])
            materials[case] = info
            if suite in LIGHT:
                materials[case]["saved_bytes_per_paper"] = role_savings(case)
    trials = []
    namespace = f"{suite}/{seed}" if suite in ABLATIONS else seed
    offset = int(seed, 16) % len(ORDERS)
    for i, model in enumerate(config["models"]):
        for j, case in enumerate(config["tasks"]):
            start = (offset + i + j) % len(ORDERS)
            for n in range(config["repeats"]):
                # Counterbalance positions within each three repeats, then reverse direction.
                cycle = (start // 3 + n // 3) % 2
                for arm in ORDERS[cycle * 3 + (start + n) % 3]:
                    key = digest(f"{namespace}/{model}/{case}/{n}/{arm}".encode())[:16]
                    trials.append(dict(id=key, model=model, case=case, repeat=n + 1,
                                       arm=arm, sha256=papers[case][arm]))
    fingerprint = digest(json.dumps(config, sort_keys=True).encode())
    plan = dict(suite=suite, config=config, config_sha256=fingerprint, seed=seed,
                sources=sources, materials=materials, trials=trials)
    if not recheck:
        plan["scorer"] = SCORER
    elif scorer is not None:
        plan["scorer"] = scorer
    return plan


def prepare(out, config, suite=SUITE):
    plan = build_plan(config, secrets.token_hex(16), suite=suite)
    out.mkdir(mode=0o700, parents=True)
    for name in ("papers", "issued", "answers", "receipts", "shots"):
        (out / name).mkdir()
    for row in plan["trials"]:
        publish(out / "papers" / (row["id"] + ".md"), prompt(row["case"], row["arm"], suite))
    publish(out / "plan.json", plan)
    return plan


def check_frozen(plan):
    # Legacy manifests bound only the assignments and images. Rebuild the
    # full plan from frozen digests without reading papers or answers.
    try:
        config = plan["config"]
        count = len(config["tasks"]) * len(config["models"]) * len(ARMS)
        if type(config["repeats"]) is not int or count * config["repeats"] != len(plan["trials"]):
            raise ValueError("旧批次计划卷数不符")
        frozen = build_plan(config, plan["seed"], suite=plan["suite"], recheck=True, previous=plan)
    except (AttributeError, KeyError, TypeError, ValueError) as error:
        raise ValueError("旧批次计划不完整或配置无效") from error
    if frozen != plan:
        raise ValueError("旧批次计划或题面已改变，与冻结版本不符")


def read_plan(out, *, recheck=False):
    if recheck and not (out / "plan.json").is_file():
        raise ValueError("缺少 plan.json，请使用含原答和回执的原始批次，结果包无法复算")
    plan = visual_review._read_object(out, "plan.json")
    suite = plan.get("suite") if isinstance(plan, dict) else None
    if not isinstance(suite, str) or suite not in (FROZEN_SUITES if recheck else PAPER_SUITES):
        raise ValueError("批次版本不匹配。旧批次请用原提交续跑，recheck 仅复查冻结的 D2 至 D7 系列原卷")
    if recheck:
        check_frozen(plan)
    elif plan != build_plan(plan["config"], plan["seed"], suite=suite):
        raise ValueError("计划、题面或代码已改变，请切回原版本")
    dispatch_guard.require_directories(out, "papers", "issued", "answers", "receipts")
    if not recheck:
        dispatch_guard.require_directories(out, "shots")
    for row in plan["trials"]:
        key = row["id"]
        paper_file = out / "papers" / f"{key}.md"
        marker = out / "issued" / key
        if paper_file.is_symlink() or marker.is_symlink() or (marker.exists() and not marker.is_file()):
            raise ValueError(f"{key} 试卷或签发标记必须为独立文件")
        if digest(paper_file.read_bytes()) != row["sha256"]:
            raise ValueError(f"{key} 试卷发生变化")
        if not marker.exists() and any(
            (out / folder / (key + suffix)).exists() for folder, suffix in
            (("answers", ".txt"), ("receipts", ".json"))
        ):
            raise ValueError(f"{key} 已有记录却缺少签发标记")
        if not recheck:
            read_record(out, row)
    return plan


def collect(out, row, config, guard):
    key = row["id"]
    payload = (out / "papers" / f"{key}.md").read_bytes()
    if digest(payload) != row["sha256"]:
        raise ValueError(f"{key} 试卷发生变化")
    if not guard.claim(row["model"], out / "issued" / key):
        return None
    print(row["model"], row["case"], key, flush=True)
    start = time.monotonic()
    error = ""
    try:
        if config["host"] == "demo":
            text, usage, status = fixture(row["case"]), {}, "ok"
        else:
            text, usage, status = model_hosts.request(config, row["model"], payload.decode())
        data = text.encode()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        data, usage, status, error = b"", {}, "error", model_hosts.diagnostic(exc)
    seconds = None if config["host"] == "demo" else round(time.monotonic() - start, 3)
    publish(out / "answers" / f"{key}.txt", data)
    publish(out / "receipts" / f"{key}.json", dict(id=key, prompt=row["sha256"], answer=digest(data),
            status=status, error=error, usage=usage, seconds=seconds))

    # Score before the next claim so even offline violations can pause this model.
    result = grade(out, row, config, out)
    guard.record(row["model"], result["status"])
    return result


def dispatch(out, plan, jobs, guard):
    def run_model(model):
        results = {}
        try:
            for row in plan["trials"]:
                if row["model"] != model or (out / "issued" / row["id"]).exists():
                    continue
                result = collect(out, row, plan["config"], guard)
                if result is None:
                    break
                results[row["id"]] = result
        except BaseException:
            guard.stop()
            raise
        return results

    models = plan["config"]["models"]
    if jobs == 1:
        return {k: v for model in models for k, v in run_model(model).items()}
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        try:
            return {k: v for group in pool.map(run_model, models) for k, v in group.items()}
        finally:
            # In-flight requests may finish. The guard rejects further claims.
            guard.stop()


def read_record(out, row):
    key = row["id"]
    receipt = out / "receipts" / f"{key}.json"
    answer = out / "answers" / f"{key}.txt"
    if receipt.is_symlink() or answer.is_symlink():
        raise ValueError(f"{key} 回执或原答不可使用符号链接")
    if not receipt.exists() or not answer.exists():
        return None
    record, data = visual_review._read_object(out / "receipts", receipt.name), answer.read_bytes()
    if (record["id"] != key or record["prompt"] != row["sha256"] or record["answer"] != digest(data)
            or record["status"] not in ("ok", "error", "truncated")):
        raise ValueError(f"{key} 回执或原答不匹配")
    elapsed = record["seconds"]
    if elapsed is not None and (type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0):
        raise ValueError(f"{key} 耗时无效")
    if not isinstance(record["usage"], dict) or not isinstance(record["error"], str):
        raise ValueError(f"{key} 回执字段无效")
    for name in ("input_tokens", "output_tokens"):
        n = record["usage"].get(name)
        if n is not None and (type(n) is not int or n < 0):
            raise ValueError(f"{key} 用量无效")
    return record, data


def _usage(record):
    inputs, outputs = (record["usage"].get(k) for k in ("input_tokens", "output_tokens"))
    return dict(input_tokens=inputs, output_tokens=outputs, seconds=record["seconds"],
                tokens=inputs + outputs if inputs is not None and outputs is not None else None)


def _check_usage(saved, record):
    if saved["dispatch"] not in ("answered", "error"):
        return
    if any(saved[name] != ("" if v is None else str(v)) for name, v in _usage(record).items()):
        raise ValueError(f"{saved['id']} 原答回执用量与原评分不符")
    if (record["status"] == "error") != (saved["dispatch"] == "error"):
        raise ValueError(f"{saved['id']} 原答回执状态与原评分不符")


def grade(out, row, config, source):
    key = row["id"]
    result = dict(row, status="missing", dispatch="answered", seconds=None, tokens=None,
                  input_tokens=None, output_tokens=None,
                  points=None, checks={}, screenshots=[])
    if not (source / "issued" / key).exists():
        return dict(result, dispatch="unissued", reason="未签发")
    completed = read_record(source, row)
    if completed is None:
        return dict(result, dispatch="pending", reason="已签发但未收齐回执和原答")
    record, data = completed
    result.update(_usage(record))
    if record["status"] == "error":
        return dict(result, dispatch="error", reason="模型请求失败 · " + record["error"])
    raw = data.decode()
    html = document(raw)
    if record["status"] == "truncated" or not html:
        reason = "输出被截断" if record["status"] == "truncated" else format_issue(raw)
        return dict(result, status="invalid", points=0, reason=reason)
    try:
        measured = render(config["browser"], row["case"], html, out, key)
    except (RuntimeError, subprocess.TimeoutExpired, ValueError):
        return dict(result, reason="浏览器超时或检查未完成")
    if measured["version"] != config["browser_version"]:
        raise ValueError("浏览器版本已改变，请恢复原版本")
    if "error" in measured:
        return dict(result, reason=measured["error"])
    if "invalid" in measured:
        return dict(result, status="invalid", points=0, reason=measured["invalid"])
    return dict(result, status="rated", points=sum(measured["checks"].values()), reason="",
                checks=measured["checks"], screenshots=measured["screenshots"],
                diagnostics=measured.get("diagnostics", []))


def score(out, plan, *, source=None, graded=None, paused=(), jobs=1, previous=None):
    graded = graded or {}

    def evaluate(row):
        return graded.get(row["id"]) or grade(out, row, plan["config"], source or out)

    results = []
    # Each worker renders in its own process and writes only its two ID-specific images.
    # Preserve plan order and stop scheduling the remaining pages on failure.
    pool = ThreadPoolExecutor(max_workers=jobs) if jobs > 1 else None
    try:
        pages = pool.map(evaluate, plan["trials"]) if pool else map(evaluate, plan["trials"])
        for result in pages:
            results.append(result)
            print(f"{result['id']} {result['status']}", flush=True)
    finally:
        if pool:
            pool.shutdown(cancel_futures=True)
    if source is None:
        dispatch_guard.checkpoint(out, paused)
    changes = None
    if previous is not None:
        from recheck_delta import compare
        changes = compare(previous, results, out, plan["scorer"])
    write_report(out, results, paper_suite=plan["suite"], recheck=source is not None,
                 paused=paused, changes=changes)
    visual_review.prepare(out, results)
    rated = sum(r["status"] == "rated" for r in results)
    print(f"可评 {rated}/{len(results)} · {out / 'report.html'}")
    remaining = sum(r["dispatch"] == "unissued" for r in results)
    if remaining and not source:
        print(f"剩余 {remaining} 份未签发。排查原因后用 resume 续跑，已签发卷不会重发。")
    return 0 if rated == len(results) else 1


def recheck_batch(source, out, *, jobs=1, dry_run=False, expect_answers=None, expect_coverage=None):
    if source.is_relative_to(ROOT) or out.is_relative_to(ROOT) or out.is_relative_to(source) or out.exists():
        raise ValueError("保留原目录，请选择仓库和原批次以外的新目录")
    plan = read_plan(source, recheck=True)
    config = plan["config"]
    receipts = {}
    available = completed = 0
    for row in plan["trials"]:
        result = read_record(source, row)
        if result is not None:
            completed += 1
            record, data = result
            if plan.get("scorer") == "D7.1":
                receipts[row["id"]] = record
            if record["status"] == "ok" and document(data.decode()):
                available += 1
    if not completed:
        raise ValueError("缺少原答与回执，无法从静态结果包复查交互")
    if expect_answers is not None and (expect_answers != available or available != len(plan["trials"])):
        raise ValueError(f"预期完整原答 {expect_answers} 份，可重绘 {available}/{len(plan['trials'])}，请检查原批次")
    coverage = f"{available}/{len(plan['trials'])}"
    if expect_coverage is not None and expect_coverage != coverage:
        raise ValueError(f"预期可重绘 {expect_coverage}，实际 {coverage}，请核对原始批次")
    previous = None
    if plan.get("scorer") in ARCHIVES:
        from recheck_delta import original_scores
        if plan["scorer"] == "D7.1" or (source / "dispatch.json").exists():
            visual_review._path(source, "dispatch.json")
            dispatch_guard.check_progress(source, "summary.json")
        previous = original_scores(source, plan)
        if previous is not None:
            for key, record in receipts.items():
                _check_usage(previous[key], record)
    print(f"{plan['suite']} 原卷 · {len(config['models'])} 款 · 可重绘 {available}/{len(plan['trials'])} · "
          f"{config['browser']} {config['browser_version']} · 生成与评委请求均为 0")
    if dry_run:
        return 0
    if preflight(config["browser"]) != config["browser_version"]:
        raise ValueError("复查需使用原批次浏览器版本")
    out.mkdir(mode=0o700, parents=True)
    (out / "shots").mkdir()
    # Keep the original author identities for self-review exclusion, without a dispatchable plan.
    publish(out / "plan.json", dict(suite=plan["suite"] + "-recheck", scorer=SCORER, config=config,
                                    config_sha256=plan["config_sha256"], trials=plan["trials"],
                                    source_scorer=plan.get("scorer"),
                                    sources={name: digest((HERE / name).read_bytes()) for name in FILES},
                                    source_sha256=digest((source / "plan.json").read_bytes())))
    return score(out, plan, source=source, jobs=jobs, previous=previous)


def preview(config, args, total, suite):
    effort = f" · 推理档位 {config['effort']}" if config["effort"] else ""
    print(f"{suite} · {config['host']} · {len(config['models'])} 款{effort} · {', '.join(config['models'])}")
    print(f"{', '.join(config['tasks'])} · {config['repeats']} 轮 · 本次计划 {total} 次生成请求")
    if suite in LIGHT:
        saved = [role_savings(case) for case in config["tasks"]]
        full = {D6: D6_FULL, D5: D5_FULL, LITE: "D4"}.get(suite, "同题双角色全文")
        print(f"轻量双角色每卷比 {full} 少 {min(saved)}–{max(saved)} 个 UTF-8 字节，实际 Token 看回执")
    if suite in D7_SUITES:
        print(f"生成计划共 {len(config['tasks'])} 题，每卷最多一个专项段落。")
        if config["repeats"] % 3:
            print("各组出场位置未完全平衡。建议 --repeats 3，先确认请求预算。")
        else:
            print("每三轮平衡三组位置。")
    if not args.dry_run and args.max_requests is not None and total > args.max_requests:
        raise ValueError("本次生成请求数超出上限，未派发任何试卷")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    listing = modes.add_parser("list", help="list models without inference")
    listing.add_argument("--host", choices=HOSTS[:2], required=True)
    run = modes.add_parser("run", allow_abbrev=False, help="start a batch, may consume quota")
    resume = modes.add_parser("resume", allow_abbrev=False, help="send unissued trials only, may consume quota")
    recheck = modes.add_parser("recheck", allow_abbrev=False,
                               help="check frozen D2 through D7 answers offline in a new directory")
    recheck.add_argument("--jobs", type=int, default=1, help="parallel offline renderers (default 1)")
    recheck.add_argument("--dry-run", action="store_true", help="verify saved inputs without browser or inference")
    count = recheck.add_mutually_exclusive_group()
    count.add_argument("--expect-answers", type=int, help="require a complete batch of exactly this size")
    count.add_argument("--expect-coverage", help="require the exact replayable/planned count, e.g. 474/480")
    recheck.add_argument("source", type=Path)
    recheck.add_argument("--out", type=Path, required=True)
    demo = modes.add_parser("demo", help="use synthetic answers, no inference")
    modes.add_parser("pack", help="export anonymous and scored ZIPs offline").add_argument("out", type=Path)
    modes.add_parser("visual", help="reveal independent visual scores offline").add_argument("out", type=Path)
    modes.add_parser("score", help="render and score saved answers offline").add_argument("out", type=Path)
    for mode in (run, resume, demo):
        mode.add_argument("--out", type=Path, required=True)
    for mode in (run, resume):
        mode.add_argument("--host", choices=HOSTS, required=True)
        mode.add_argument("--program", type=Path)
        mode.add_argument("--jobs", type=int, default=1)
        dispatch_guard.options(mode)
        mode.add_argument("--dry-run", action="store_true", help="preview requests without generating pages")
        mode.add_argument("--max-requests", type=int, help="cap new requests for this invocation")
    for mode in (run, demo):
        mode.add_argument("--suite", choices=PAPER_SUITES, default=SUITE,
                          help="D7, D6 and D5 use role excerpts, -full uses both full roles. Default D3 keeps five tasks.")
        mode.add_argument("--browser", choices=CHANNELS, default="chrome")
        selection = mode.add_mutually_exclusive_group()
        selection.add_argument("--tasks", nargs="+", choices=CATALOG)
        selection.add_argument("--set", dest="selection", choices=SETS,
                               help="D7 defaults to development (24), excluding two holdouts. D5/D6 default to 20.")
    demo.set_defaults(host="demo", jobs=1, repeats=1, timeout=600, effort=None, pause_errors=0, pause_invalid=0)
    selection = run.add_mutually_exclusive_group(required=True)
    selection.add_argument("--models", nargs="+")
    selection.add_argument("--all", action="store_true")
    run.add_argument("--exclude", nargs="+", default=[],
                     help="exclude exact catalog names from --all before calculating the request count")
    run.add_argument("--effort", help="Codex reasoning effort (default medium, auto uses each model’s default)")
    run.add_argument("--timeout", type=int, default=600)
    run.add_argument("--repeats", type=int, default=1)
    args = parser.parse_args(argv)
    if args.mode == "list":
        version, catalog = model_hosts.catalog(args.host)
        print(version, f"· {len(catalog)} 款，原五题每轮 {len(catalog) * len(CASES) * len(ARMS)} 次，"
              f"D6 全题每轮 {len(catalog) * len(ALL_CASES) * len(ARMS)} 次生成请求，"
              f"D7 默认每轮 {len(catalog) * len(select_cases(D7)) * len(ARMS)} 次")
        print(*sorted(catalog), sep="\n")
        return 0
    out = args.out.expanduser().resolve()
    if out.is_relative_to(ROOT) or getattr(args, "jobs", 1) < 1:
        raise ValueError("使用仓库外的目录，并发数至少为 1")
    if args.mode == "recheck":
        return recheck_batch(args.source.expanduser().resolve(), out, jobs=args.jobs,
                             dry_run=args.dry_run, expect_answers=args.expect_answers, expect_coverage=args.expect_coverage)
    if args.mode == "pack":
        visual_review.pack(out)
        print(out / "blind.zip", out / "results.zip", sep="\n")
        return 0
    if args.mode == "visual":
        visual_review.reveal(out)
        print(out / "visual-report.html")
        return 0
    if args.mode in ("run", "resume", "demo"):
        guard = dispatch_guard.DispatchGuard(args)
        if args.mode != "demo":
            guard.describe()
    if args.mode in ("resume", "score"):
        plan = read_plan(out)
        paused = dispatch_guard.check_progress(out, "summary.json")
        visual_review.check_rerender(out)
        config = plan["config"]
        if args.mode == "resume":
            if args.host != config["host"]:
                raise ValueError("宿主不匹配")
            _, env = environment(args.host, args.program, config["models"], config["effort"])
            if env != config["environment"]:
                raise ValueError("客户端、程序或模型已改变")
            remaining = sum(not (out / "issued" / r["id"]).exists() for r in plan["trials"])
            preview(config, args, remaining, plan["suite"])
            if args.dry_run:
                return 0
        if preflight(config["browser"]) != config["browser_version"]:
            raise ValueError("浏览器版本已改变，请恢复原版本")
    else:
        if out.exists():
            raise ValueError("目录已存在，请使用新目录")
        selection = "all" if args.tasks and args.suite in D7_SUITES else args.selection
        available = select_cases(args.suite, selection)
        if args.tasks and not set(args.tasks).issubset(available):
            raise ValueError("新题需要指定 --suite D5 或 D6 系列，产品题仅适用于 D7 系列")
        args.tasks = args.tasks or available
        if args.mode == "demo":
            models, env = [DEMO], {}
        else:
            if args.host == "codex" and args.effort is None:
                args.effort = "medium"
            if args.exclude and not args.all:
                raise ValueError("--exclude 仅搭配 --all 使用")
            models, env = environment(args.host, args.program, args.models, args.effort, args.exclude)
        config = dict(host=args.host, models=models, environment=env, tasks=args.tasks,
                      repeats=args.repeats, effort=args.effort, timeout=args.timeout, browser=args.browser)
        validate(config)
        if args.mode == "run":
            preview(config, args, len(models) * len(args.tasks) * len(ARMS) * args.repeats, args.suite)
            if args.dry_run:
                return 0
        config["browser_version"] = preflight(args.browser)
        plan = prepare(out, config, args.suite)
    if args.mode == "score":
        return score(out, plan, paused=paused)
    print(f"{len(plan['trials'])} 份匿名卷 · {out}")
    graded = dispatch(out, plan, args.jobs, guard)
    return score(out, plan, graded=graded, paused=guard.paused)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError, KeyError, TypeError) as error:
        sys.exit(f"批测中止 · {error}")
