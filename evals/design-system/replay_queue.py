"""List D6 review candidates locally and compare them only after verified offline regrading."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path

import bench
import compare_report
from model_hosts import validate_model
from trial import ALL_CASES, D6_SUITES, ROOT, SCORER
import visual_review


# Select by the original checks. Never depend on model names, scores alone or a fixed set of IDs.
_PRICE = "product 含多个无法区分的数值，请复核当前数值及其单位"
_QUOTA = ("保存失败保留草稿并显示错误", "还原清除草稿与提示",
          "另一种无效输入不能覆盖新结果", "回车还原到最近保存的值")
_MODES = {"trains": "按时间排序", "energy": "切换日期", "expenses": "切换人均"}
_FILTER = "空格筛选保留当前模式并重算汇总"
_INITIAL = ("窄屏直开内容、布局与初始状态", "宽屏直开内容、布局与初始状态")
_FOCUS = (*_INITIAL, *_QUOTA, _FILTER, "原模式直接筛选", "展开保留操作结果和布局", "缩窄保留操作结果和布局")
# Report only known labels. No raw answers, arbitrary CSV text, model names or directory paths.
_SIGNALS = ("多个无法区分的数值", "未确认前置模式切换", "未确认前置草稿或上次保存结果",
            "切屏检查缺少前置操作结果", "操作未执行", "操作前已是目标状态",
            "页面超出可用宽度", "筛选开关状态不符", "可见行编号或顺序不符", "行内容、单位或状态不符",
            "可见行汇总或单位不符", "输入值未保留或不符", "已保存结果不符", "错误提示未清除",
            "错误提示不可见", "错误提示缺少「总和」", "错误提示颜色或 --warning 变量不符")


def _reason(row):
    if row["status"] != "rated" or row["points"] == "10":
        return None
    case = row["case"]
    checks = row["observed"]
    if case == "cart" and _PRICE in row["notes"]:
        return "商品编号与单价"
    if case == "quota" and any(checks.get(label) is False for label in _QUOTA):
        return "保存与还原"
    if (case in _MODES and checks.get(_FILTER) is False
            and checks.get(_MODES[case] + "后行与汇总正确") is True
            and all(checks.get(label) is True for label in _INITIAL)):
        return "切换模式后空格筛选"
    return None


def _rows(directory):
    rows = list(visual_review._scores(directory))
    if not rows:
        raise ValueError("评分表为空")
    compare_report._group(rows)  # Unique IDs, valid paths and exactly three arms per group.
    for row in rows:
        validate_model(row["model"])
        if row["case"] not in ALL_CASES or row["status"] not in compare_report.STATUS:
            raise ValueError("题目或评分状态无效")
        if row["screenshots"] != (visual_review._images(row["id"]) if row["status"] == "rated" else []):
            raise ValueError("评分状态与截图列不符")
        row["observed"] = json.loads(row["checks"])
        if row["status"] != "rated" and row["observed"] != {}:
            raise ValueError("缺测或无效卷不应有交互记录")
        notes = json.loads(row.get("diagnostics", "null"))
        if not isinstance(notes, list) or len(notes) > 8 or not all(isinstance(n, str) for n in notes):
            raise ValueError("诊断记录无效")
        row["notes"] = notes
    return rows


def _verified_recheck(source, before, target):
    # A CSV export can locate candidates but cannot establish that identical answers were replayed.
    original = bench.read_plan(source, recheck=True)
    if original["suite"] not in D6_SUITES or original.get("scorer") != "D6.1":
        raise ValueError("需使用 D6 或 D6-full 的原始 D6.1 批次")
    visual_review._verified(source, before)
    issued = {row["id"] for row in before if row.get("dispatch") != "unissued"}
    for trial in original["trials"]:
        if trial["id"] not in issued:
            continue
        if not (source / "issued" / trial["id"]).is_file() or bench.read_record(source, trial) is None:
            raise ValueError("缺少已签发的原答或回执，无法核对复算")
    after = _rows(target)
    replay = visual_review._source_plan(target, after)
    visual_review._verified(target, after, plan=replay)
    if (replay["suite"] != original["suite"] + "-recheck" or replay.get("scorer") != SCORER
            or replay.get("source_scorer") != original["scorer"]
            or replay.get("source_sha256") != bench.digest((source / "plan.json").read_bytes())
            or replay["config"] != original["config"] or replay["trials"] != original["trials"]):
        raise ValueError("需要同一批次的完整复算结果，请核对计划、版本和编号")
    return {row["id"]: row for row in after}


def _result(row):
    if row["status"] != "rated":
        return dict(status=row["status"], points=None, failed_focus=None, signals=["复算未取得可评页面"])
    signals = [label for label in _SIGNALS if any(label in note for note in row["notes"])]
    failed = [label for label in _FOCUS if row["observed"].get(label) is False]
    return dict(status="rated", points=int(row["points"]), failed_focus=failed, signals=signals)


def report(source, recheck=None, expect=None):
    rows = _rows(source)
    candidates = [(row, reason) for row in rows if (reason := _reason(row))]
    if expect is not None and len(candidates) != expect:
        raise ValueError(f"预期 {expect} 份，筛出 {len(candidates)} 份，请核对原始批次")
    after = _verified_recheck(source, rows, recheck) if recheck else None
    items = []
    for row, reason in candidates:
        key = row["id"]
        old = _result(row)
        new = _result(after[key]) if after else None
        delta = new["points"] - old["points"] if new and new["status"] == "rated" else None
        items.append(dict(id=key, case=row["case"], arm=row["arm"], reason=reason,
                          before=old, after=new, delta=delta))
    return dict(rows=len(rows), candidates=len(items), counts=Counter(item["reason"] for item in items),
                comparable=sum(item["delta"] is not None for item in items),
                note=(f"D6.1 → {SCORER}，仅比较同批原答的可评分项，分差含重绘影响" if after else
                      "仅依据评分表列出候选，未复算。缺少原答、回执、计划或完整复算结果时不能判定误判。"),
                items=items)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("source", type=Path, help="原始 D6 批次目录，或结果包解压后的 scores.csv")
    parser.add_argument("--recheck", type=Path, help="bench.py recheck 的完整输出目录")
    parser.add_argument("--expect", type=int, help="核对候选份数，其他批次可不填")
    parser.add_argument("--out", type=Path, help="批次与仓库外的新 JSON 文件，默认打印")
    args = parser.parse_args(argv)
    source = args.source.expanduser()
    source = (source.parent if source.name == "scores.csv" else source).resolve()
    target = args.recheck.expanduser().resolve() if args.recheck else None
    data = report(source, target, args.expect)
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    if args.out:
        path = args.out.expanduser()
        if any(path.resolve().is_relative_to(folder) for folder in (source, target, ROOT) if folder):
            raise ValueError("请在仓库和批次目录外创建新文件")
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf-8") as stream:
            stream.write(payload + "\n")
        print(f"候选 {data['candidates']} 份，可比 {data['comparable']} 份。{data['note']}")
    else:
        print(payload)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f"未能核对候选，请检查原始数据与目录。{error}") from None
