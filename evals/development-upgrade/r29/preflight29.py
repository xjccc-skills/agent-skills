"""Describe capabilities from the ordinary strict grader, without changing a run."""
import bootstrap29
from materials28 import expected
from paper import decode
from report23 import table
from report24 import fraction
from scoring import write_csv

BOUNDED = "edge-money2"
CHECK_TASKS = ["next-simple2", "next-repo2", BOUNDED]
TOOL_TASKS = ["read1", "read2", "read9"]
UNOBSERVED = ("missing", "error")


def _development(rows):
    first = [r for r in rows if r["first_status"] not in UNOBSERVED]
    scopes = [r["first_scope"] for r in first if r["first_scope"] is not None]
    # An empty edit set can be syntactically valid without demonstrating a bounded solution.
    bounded = [r for r in first if r["task"] == BOUNDED]
    limits = sum(r["first_issue"] in ("ast_limit", "length_limit") for r in bounded)
    within = sum(r["first_status"] == "ok" and r["first_scope"] == 1 for r in bounded)
    due = [r for r in first if r["retry_reason"]]
    retries = [r for r in due if r["status"] not in UNOBSERVED]
    public = sum(r["status"] == "ok" and not any(
        key.startswith("public.") for key in decode(r["last_failures"])
    ) for r in retries)
    return dict(planned=len(rows), observed=len(first), first_pass=sum(r["first"] for r in first),
                compliant=sum(r["first_status"] == "ok" for r in first),
                invalid=sum(r["first_status"] == "invalid" for r in first),
                json_errors=sum(r["first_issue"] == "json" for r in first),
                field_errors=sum(r["first_issue"] == "fields" for r in first),
                limit_errors=limits,
                truncated=sum(r["first_status"] == "truncated" for r in first),
                scope=sum(scopes), scope_n=len(scopes), within=within, limit_n=limits + within,
                retry_due=len(due), retry_n=len(retries), retry_public=public,
                retry_pass=sum(r["complete"] for r in retries))


def _tools(rows):
    observed = [r for r in rows if r["tool_offered"] and r["first_status"] not in UNOBSERVED]
    result = dict(tool_planned=len(rows), tool_observed=len(observed),
                  tool_reads=sum(r["read_state"] == "read" for r in observed))
    for arm, name in (("P", "control"), ("N", "autonomous")):
        for positive, suffix in ((True, "read"), (False, "skip")):
            key = name + "_" + suffix
            group = [r for r in observed if r["arm"] == arm and bool(expected(r["task"])) == positive]
            # The grader requires both the recorded page set and the returned stamps.
            result[key] = sum(r["complete"] for r in group)
            result[key + "_n"] = len(group)
    return result


def diagnose(out, batches):
    plan, rows, _ = batches["check"]
    probes = batches["tools"][1] if "tools" in batches else []
    results = [dict(model=model, **_development([r for r in rows if r["model"] == model]),
                    **_tools([r for r in probes if r["model"] == model]))
               for model in plan["config"]["models"]]
    write_csv(out / "preflight.csv", results)
    lines = ["# R29 能力预检", "",
             "开发预检仅使用公共题面，按原答评分。预检不计入正式成绩，不调整模型预算或评分。"
             "分母排除宿主错误和缺卷，保留无效和截断。横线表示无可判定样本。"]
    table(lines, ["型号", "收到首答/计划", "交卷合规", "无效（其中 JSON 错误）", "截断", "范围", "表达式限额",
                  "首答通过", "收到返工/应返工", "返工通过公开检查", "返工通过全部检查"],
          ((r["model"], fraction(r["observed"], r["planned"]), fraction(r["compliant"], r["observed"]),
            f'{r["invalid"]}（{r["json_errors"]}）', r["truncated"], fraction(r["scope"], r["scope_n"]),
            fraction(r["within"], r["limit_n"]), fraction(r["first_pass"], r["observed"]),
            fraction(r["retry_n"], r["retry_due"]), fraction(r["retry_public"], r["retry_n"]),
            fraction(r["retry_pass"], r["retry_n"])) for r in results))
    lines.extend(["", "交卷合规包含结构与表达式校验。编辑范围只统计有对应判据的首答。"
                  "金额题提交了规定的修改且表达式合规，才算满足限额。明确超过字符或节点上限计失败，其他情况留空。"
                  "返工答卷先检查交卷要求和公开样例，最终通过还需满足隐藏检查。", "",
                  "## 工具与按需阅读", ""])
    if probes:
        lines.append("开放同一菜单，分别核对指定和自主选页。须读题覆盖单页和双页，"
                     "实读卷数只计有读页记录的答卷。须读题还需读对页并返回正确校验码，跳过题须未读页并交空对象。")
        keys = ("control_read", "control_skip", "autonomous_read", "autonomous_skip")
        table(lines, ["型号", "可观测/计划", "实读卷数", "指定读", "指定跳过", "自主读", "自主跳过"],
              ((r["model"], fraction(r["tool_observed"], r["tool_planned"]), r["tool_reads"],
                *(fraction(r[k], r[k + "_n"]) for k in keys)) for r in results))
    else:
        lines.append("未测工具调用与自主选页。")
    (out / "PREFLIGHT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return results
