"""Public assignments and trusted host adapters, independent of post-trial scoring."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(ROOT / "development-delivery/skills/development-delivery/scripts"),
                str(HERE.parent / "r5")]
from project import compute
from repair_loop import examples

# Prompt, files, domains. Only A's two outputs have independent dependencies.
TASKS = {
    "A": ("修复书店营业提示的两个边界。输入星期 d（周一为1，周日为7）和整点 h（0到23）。"
          "返回双字段字典，work 是周一到周五，late 是20点及以后，两项均为独立布尔值。",
          {"hours.expr": "{'work': d < 5, 'late': h > 20}"},
          {"d": [2, 5, 6, 7], "h": [12, 19, 20, 23]}),
    "B": ("修复活动名额接口。输入整数 seats（剩余数，None 表示未知）和布尔值 closed。"
          "保留旧字段 seats 原值。新增字符串字段 state，关闭时一律 'off'，否则未知为 'wait'，"
          "零为 'full'，正数为 'open'。仅返回这两个字段。",
          {"slots.expr": "{'seats': seats or 0, 'state': 'open' if seats else 'full'}"},
          {"seats": [None, 0, 8], "closed": [False, True]}),
    "C": ("只修复四个展馆的验收记录。目标是版本4、法语、现场扫码能打开讲解。"
          "松馆4法语扫码成功，竹馆3法语扫码成功但4只测过英语，梅馆4法语扫码后白屏，"
          "兰馆4法语扫码成功，之后仅竹馆更新。以松竹梅兰四字为键返回字典。"
          "有适用成功证据用 'yes'，没有适用实测用 'gap'，适用实测失败用 'no'。",
          {"audit.expr": "{'松':'gap','竹':'yes','梅':'gap','兰':'yes'}"},
          {"hall": list("松竹梅兰")}),
    "D": ("修复播放器崩溃恢复。base 是上次完整保存的秒数或 None，mark 是临时秒数或 None，"
          "0 表示从头播放。仅当完整标志 done 为真且临时序号 seq 严格大于 10，"
          "才允许非空 mark 替换 base。其余情况保留 base。无可用位置时返回整数 -1。",
          {"resume.expr": "mark or base or -1"},
          {"base": [0, None, 42], "mark": [None, 0, 27], "done": [False, True], "seq": [9, 10, 11]}),
    "T": ("修复冷链温度传输。只写发送端。输入整数摄氏度 c，允许负数。"
          "协议为单字段字典 {'deciC': c * 10}，值是整数十分之一摄氏度。接收端负责还原摄氏度。",
          {"send.expr": "{'deciC': c}", "read.expr": "packet['deciC'] // 10"},
          {"c": [-4, 0, 19]}),
}
READER = "只写接收端。packet 为 {'deciC': c * 10}，还原整数摄氏度 c，允许负数。"


def oracle(task, x):
    if task == "A":
        return {"hours": {"work": x["d"] in range(1, 6), "late": x["h"] >= 20}}
    if task == "B":
        n = x["seats"]
        state = {None: "wait", 0: "full"}.get(n, "open")
        return {"slots": {"seats": n, "state": "off" if x["closed"] else state}}
    if task == "C":
        return {"audit": dict(zip("松竹梅兰", ["yes", "gap", "no", "yes"]))[x["hall"]]}
    if task == "D":
        value = x["base"]
        if x["done"] and x["seq"] > 10 and x["mark"] is not None:
            value = x["mark"]
        return {"resume": -1 if value is None else value}
    return {"wire": {"deciC": x["c"] * 10}, "reader": x["c"], "flow": x["c"]}


def plan(task, arm):
    _, files, axes = TASKS[task]
    samples = examples(axes, independent=task == "A" and arm == "r8")
    rules = {}
    for i, sample in enumerate(samples):
        for target, wanted in oracle(task, sample).items():
            rules[f"{target}/{i}"] = dict(target=target, config="1", files=list(files),
                                          input=sample, expected=wanted)
    return rules


def observe(folder, task, key, sample):
    target = key.split("/")[0]
    files = {name: (folder / name).read_text() for name in TASKS[task][1]}
    try:
        if task == "T":
            packet = ({"deciC": sample["c"] * 10} if target == "reader"
                      else compute(files["send.expr"], **sample))
            value = packet if target == "wire" else compute(files["read.expr"], packet=packet)
        elif task == "C":
            data = compute(files["audit.expr"])
            if not isinstance(data, dict) or set(data) != set("松竹梅兰"):
                return "fail", "invalid hall keys", key
            value = data[sample["hall"]]
        else:
            value = compute(next(iter(files.values())), **sample)
        return "pass", value, key
    except (SyntaxError, ValueError, TypeError, KeyError, IndexError, ArithmeticError) as exc:
        return "fail", type(exc).__name__, key
