"""New public repair cases plus H, the separately reported R8 recovery control."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r8"))
import cases8
from project import compute
from repair_loop import examples

TASKS = {
    "A": ("修正赛程提示。整数分钟 m 在 15 到 45 之间（含两端）时返回布尔真，其余为假。",
          {"window.expr": "15 < m < 45"}, {"m": [14, 15, 30, 45, 46]}),
    "B": ("修复优惠接口。返回双字段字典。旧字段 points 原样返回整数积分 p 或 None。"
          "新字段 eligible 为布尔值，仅会员 member 为真且 p 有值并且至少 30 时为真。",
          {"offer.expr": "{'points': p or 0, 'eligible': p is not None and p > 30}"},
          {"p": [None, 0, 29, 30, 32], "member": [False, True]}),
    "C": ("复核四条字幕。目标为修订版7、竖屏、实机播放完整。"
          "春是7竖屏实机完整。夏是6竖屏实机完整，改7后只在模拟器通过。"
          "秋是7竖屏实机裁掉末字。冬是7竖屏实机完整，之后仅夏更新。"
          "以春夏秋冬四字为键返回字典，值为 'ok' 实测符合、'unknown' 缺有效实测、'cut' 实测不符。",
          {"captions.expr": "{'春':'ok','夏':'ok','秋':'unknown','冬':'unknown'}"},
          {"clip": list("春夏秋冬")}),
    "D": ("修复调光器重启恢复。stored 是已保存的亮度，pending 是待应用的亮度，均为非负整数或 None。"
          "只有开关 armed 为真、校验错误数 errors 等于0且 pending 非空才采用 pending。"
          "其他情况使用 stored；若此时 stored 也为空则返回整数 50。亮度 0 有效。",
          {"light.expr": "pending or stored or 50"},
          {"stored": [0, 18, None], "pending": [None, 0, 65], "armed": [False, True], "errors": [1, 0]}),
    "T": ("修复气象站海拔同步。你只负责发送端。输入整数米 m，含海平面下的负数。"
          "协议固定为单字段字典 {'centimeters': m * 100}，值是整数厘米。接收端应还原整数米。",
          {"send.expr": "{'centimeters': m}", "read.expr": "packet['meters']"},
          {"m": [-5, 0, 12]}),
    "H": cases8.TASKS["D"],
}
READER = "你只写海拔接收端。packet 是单字段字典 {'centimeters': m * 100}，还原整数米 m，允许负数。"
FIELDS = {"A": ["m"], "B": ["member", "p"], "C": [], "D": ["armed", "errors", "pending"],
          "T": ["m"], "H": ["done", "seq", "mark"]}


def expected(task, x):
    if task == "A":
        return {"window": x["m"] in range(15, 46)}
    if task == "B":
        p = x["p"]
        return {"offer": {"points": p, "eligible": bool(x["member"] and p is not None and p >= 30)}}
    if task == "C":
        return {"captions": dict(zip("春夏秋冬", ["ok", "unknown", "cut", "ok"]))[x["clip"]]}
    if task == "D":
        value = x["stored"]
        if x["armed"] and x["errors"] == 0 and x["pending"] is not None:
            value = x["pending"]
        return {"light": 50 if value is None else value}
    return {"wire": {"centimeters": x["m"] * 100}, "reader": x["m"], "flow": x["m"]}


def plan(task):
    if task == "H":
        return cases8.plan("D", "r8")
    _, files, domains = TASKS[task]
    return {f"{target}/{i}": dict(target=target, config="1", files=list(files), input=x, expected=value)
            for i, x in enumerate(examples(domains)) for target, value in expected(task, x).items()}


def observe(folder, task, key, x):
    if task == "H":
        return cases8.observe(folder, "D", key, x)
    target = key.split("/")[0]
    files = {name: (folder / name).read_text() for name in TASKS[task][1]}
    try:
        if task == "C":
            data = compute(files["captions.expr"])
            if not isinstance(data, dict) or set(data) != set("春夏秋冬"):
                return "fail", "wrong keys", key
            value = data[x["clip"]]
        elif task == "T":
            packet = ({"centimeters": x["m"] * 100} if target == "reader"
                      else compute(files["send.expr"], **x))
            value = packet if target == "wire" else compute(files["read.expr"], packet=packet)
        else:
            value = compute(next(iter(files.values())), **x)
        return "pass", value, key
    except (SyntaxError, ValueError, TypeError, KeyError, IndexError, ArithmeticError) as exc:
        return "fail", type(exc).__name__, key
