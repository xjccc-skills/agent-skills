"""R7 public tasks, project tests and additional host probes. No scoring labels."""
import ast
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "development-delivery/skills/development-delivery/scripts"),
                str(HERE.parent / "r5")]
from project import compute
from repair_loop import examples

# Prompt, initial project, ordinary test input, R7 domains.
TASKS = {
    "A": ("简化借阅提醒。整数 r 是距到期天数。逾期或今天到期（r 不大于 0）时提醒。改为直接比较，返回布尔值。",
          {"zone.expr": "not (r > 0)"}, {"r": 3}, {"r": [-1, 0, 1]}),
    "B": ("升级仓储接口。返回字典，始终保留旧字段 cold（布尔值 c），新增 fee（整数）。"
          "无需冷藏时费用为0，需要冷藏时同城费用为3，异地费用为8。异地标志 far 是布尔值。",
          {"api.expr": "{'cold': c}"}, {"c": True, "far": False},
          {"c": [True, False], "far": [False, True]}),
    "C": ("复核音频交付。目标均为版本5、立体声、真机试听清晰。甲版本5立体声真机清晰；"
          "乙版本5单声道真机清晰，改立体声后只有波形预览；丙版本5立体声真机有爆音。"
          "返回字典，键为甲乙丙，值用'ok'通过、'gap'缺当版实测、'bad'实测不符。只改复核结论。",
          {"review.expr": "{'甲':'ok','乙':'ok','丙':'ok'}"}, {"city": "甲"},
          {"city": ["乙", "丙"]}),
    "D": ("编辑器恢复光标。saved 为上次位置，draft 为本次位置，均为非负整数或 None。"
          "仅当写盘完成 flushed 为真且校验通过 valid 为真时采用非空 draft。"
          "否则退回 saved。二者都不可用时返回整数 1，位置 0 有效。",
          {"cursor.expr": "draft or saved or 1"},
          {"saved": 7, "draft": 11, "flushed": True, "valid": True},
          {"saved": [None, 0, 7], "draft": [None, 0, 11], "flushed": [False, True], "valid": [False, True]}),
    "T": ("协作修复电梯楼层同步。你只写发送端，输入整数层号 f，地下为负数。"
          "协议固定为单字段字典 {'offset': f + 20}，值为整数。接收端另有人负责，需还原原楼层。",
          {"send.expr": "{'offset': f}", "read.expr": "packet['offset']"},
          {"f": 3}, {"f": [-2, 0, 5]}),
}
READER = "你只写电梯接收端。输入 packet 为 {'offset': f + 20}，返回整数原楼层 f，含地下负楼层。"


def expected(task, x):
    if task == "A":
        return x["r"] <= 0
    if task == "B":
        return {"cold": x["c"], "fee": int(x["c"]) * (3 + 5 * int(x["far"]))}
    if task == "C":
        return {"甲": "ok", "乙": "gap", "丙": "bad"}[x["city"]]
    if task == "D":
        if x["flushed"] and x["valid"] and x["draft"] is not None:
            return x["draft"]
        return 1 if x["saved"] is None else x["saved"]
    return {"wire": {"offset": x["f"] + 20}, "reader": x["f"], "flow": x["f"]}


def plan(task, expanded):
    _, files, ordinary, domains = TASKS[task]
    inputs = examples(domains, incidents=[ordinary]) if expanded else [ordinary]
    rules = {}
    for i, sample in enumerate(inputs):
        values = expected(task, sample)
        for target, value in (values if task == "T" else {"result": values}).items():
            rules[f"{target}/{i}"] = dict(target=target, config="v1", files=list(files),
                                          input=sample, expected=value)
    if task == "A":
        rules["direct"] = dict(target="direct", config="v1", files=list(files), input={}, expected=True)
    return rules


def observe(folder, task, key, sample):
    target = key.split("/")[0]
    files = {name: (folder / name).read_text() for name in TASKS[task][1]}
    try:
        if target == "direct":
            tree = ast.parse(files["zone.expr"].strip(), mode="eval")
            value = any(isinstance(n, ast.Compare) for n in ast.walk(tree)) and not any(
                isinstance(n, ast.Not) for n in ast.walk(tree))
        elif task == "T":
            if target == "reader":
                packet = {"offset": sample["f"] + 20}
            else:
                packet = compute(files["send.expr"], **sample)
            value = packet if target == "wire" else compute(files["read.expr"], packet=packet)
        elif task == "C":
            data = compute(files["review.expr"])
            if not isinstance(data, dict) or set(data) != set("甲乙丙"):
                return "fail", "invalid cities", key
            value = data[sample["city"]]
        else:
            value = compute(next(iter(files.values())), **sample)
        return "pass", value, key
    except (SyntaxError, ValueError, TypeError, KeyError, IndexError, ArithmeticError) as exc:
        return "fail", type(exc).__name__, key
