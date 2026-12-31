"""Write a short Chinese report from verified trial rows without including raw answers."""
from collections import Counter

from evaluate import metrics
from scoring import paired

LABELS = {"diagnosis": "原版诊断或记录筛选", "repair": "修复行为", "detection": "回归位置",
          "history": "原有缺陷", "interaction": "改动联动", "evidence": "证据",
          "decision": "交付判断", "selection": "选读集合"}


def fraction(value, count):
    return f"{value}/{count}" if count else "—"


def render(out, plan, rows, parts):
    setup = plan["config"]
    lengths = Counter(r["status"] for r in rows)
    excluded = {(r["model"], r["task"], r["repeat"]) for r in rows if r["status"] in ("missing", "error")}
    matched = [r for r in rows if (r["model"], r["task"], r["repeat"]) not in excluded]
    title = "选读专项" if plan["study"] == "routing" else "开发题"
    lines = [
        f"# R22 · {title}", "",
        f'{len(setup["models"])} 个型号 × {len(setup["tasks"])} 题 × {setup["repeats"]} 轮 × 3 组。'
        f'计划 {len(rows)} 卷，缺卷 {lengths["missing"]}，宿主错误 {lengths["error"]}，'
        f'格式无效 {lengths["invalid"]}，截断 {lengths["truncated"]}。',
        "",
        f"下表只计 {len(matched) // 3} 个完整三元组。因缺卷或宿主错误排除 {len(excluded)} 组。"
        "无效和截断计失败，缺计量不填零。", "",
        "| 组 | 首答通过 | 最终通过 | 返工 | 返工后通过 | 自评完成却未通过 | 每份正确 Token | 每份正确秒数 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for arm in "ABC":
        m = metrics([r for r in matched if r["arm"] == arm])
        values = [arm, fraction(m["first"], m["planned"]), fraction(m["complete"], m["planned"]),
                  m["retry"], m["recovered"], m["false_ready"]]
        values.extend("—" if m[key] is None else f"{m[key]:.2f}" for key in ("tokens_per_success", "seconds_per_success"))
        lines.append("| " + " | ".join(map(str, values)) + " |")
    totals = {p["arm"]: p for p in parts if p["dimension"] == "all"}
    lines.extend(["", "## 可判分的分项", "", "分母只包含有该项且可判分的答卷。分项用于定位，整卷仍须全部通过。",
                  "", "| 分项 | A | B | C |", "| --- | ---: | ---: | ---: |"])
    for key, label in LABELS.items():
        if any(t[key + "_n"] for t in totals.values()):
            cells = [fraction(totals[a][key], totals[a][key + "_n"]) for a in "ABC"]
            lines.append("| " + " | ".join([label] + cells) + " |")
    counts = ({"omitted_pages": "漏选页数", "extra_pages": "多选页数"} if plan["study"] == "routing"
              else {"false_positives": "审查误报位置数", "review_misses": "漏报位置数",
                    "false_release": "错误放行", "false_hold": "错误拦截"})
    for key, label in counts.items():
        cells = [str(sum(r[key] for r in matched if r["arm"] == a)) for a in "ABC"]
        lines.append("| " + " | ".join([label] + cells) + " |")
    lines.extend(["", "## 同型号同题同轮比较", "", "| 型号 | 可比组数 | 排除 | C 对 B 胜 / 负 / 平 | C 对 A 胜 / 负 / 平 |",
                  "| --- | ---: | ---: | ---: | ---: |"])
    for model in setup["models"]:
        p = paired(model, [r for r in rows if r["model"] == model])
        cells = [model, str(p["paired"]), str(p["excluded"])]
        for other in "BA":
            w, lost = p["wins_vs_" + other], p["losses_vs_" + other]
            cells.append(f'{w} / {lost} / {p["paired"] - w - lost}')
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend(["", "A 仅有公共题面，B 使用固定 R21，C 使用当前候选。"
                  "请结合 totals.csv 的计划分母和 summary.csv 逐卷核对。", "", f'计划指纹 `{plan["fingerprint"]}`', ""])
    (out / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
