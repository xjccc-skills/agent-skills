"""Theater CLI project. Neither the runtime nor the adapter imports the hidden probes."""
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r11"))
from parcel11 import INTEGER, ROOT, STARTER, STATUS, TEXT, check, validate_artifact
from output_contract import preserve
from evidence_gate import reconcile, snapshot as bindings

OWNERS = {"A": ("seat",), "B": ("stock",), "C": ("audit",), "D": ("restore",),
          "T": ("send", "read"), "R": ("locker",)}
LISTEN = json.loads((HERE / "starter/listening.json").read_text())
SOURCE = {"type": "string", "enum": [":cursor", ":saved"]}
FIELDS = {
    "seat": {"center": TEXT}, "stock": {"available": TEXT}, "audit": {key: STATUS for key in LISTEN},
    "restore": {"condition": TEXT, "incoming": SOURCE, "prior": SOURCE, "fallback": INTEGER},
    "send": {"frame": TEXT}, "read": {"seconds": TEXT}, "locker": {"blocks": TEXT},
}
GOALS = {
    "seat": "正整数座号 :seat 与 21 号座的距离不超过 3 的都属于中区。列 center 返回整数 1 或 0。",
    "stock": "容量 :capacity 为非负整数或 NULL。宿主保留原始 capacity 列。可售数 available 等于容量扣除已售 :sold 和预留 :held，负数按 0。容量未知时返回 NULL。",
    "audit": "逐区核对助听耳机。目标 mix3/headset。配置不符或受阻用 unknown。匹配的实测失败或 observed=false 用 bad。匹配且 pass 且 observed=true 才用 ok。记录 " + json.dumps(LISTEN),
    "restore": "恢复彩排播放位置 position。仅同场 :same=1 且新游标 :cursor 位于 0 到 :duration 之间（含 0 不含总时长）才替换 :saved。无可用值默认 0。旧值与游标都可能为 NULL。",
    "send": "舞台灯光协议。整数秒 :seconds 转为整数帧 frame。每秒 24 帧，零秒对应第 120 帧。允许负秒。",
    "read": "舞台灯光协议。输入 :frame 为整秒对应的整数帧，零秒为第 120 帧，每秒 24 帧。返回整数秒 seconds，允许负数。",
    "locker": "寄存计费补丁仍有误。非负整数时长 :minutes 的前 10 分钟免费，超出部分每 15 分钟计一段，不足一段向上取整。最多计 6 段。返回非负整数 blocks。",
}


def install(folder):
    shutil.copytree(HERE / "starter", folder, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copyfile(STARTER / "cli.py", folder / "cli.py")
    shutil.copyfile(STARTER / "service.py", folder / "engine.py")


def path(folder, owner):
    if owner not in FIELDS:
        raise ValueError("unknown owner")
    return folder / "rules" / ("audit.json" if owner == "audit" else owner + ".sql")


def snapshot(folder, task):
    return {k: path(folder, k).read_text() for k in OWNERS[task]}


def review(folder, claims):
    scans = json.loads((folder / "listening.json").read_text())
    plan = {k: dict(target=k, config="mix3/headset", input="audible", expected=True, files=[])
            for k in LISTEN}
    scopes = bindings({k: dict(plan[k], config=v["config"]) for k, v in scans.items()}, folder)
    receipts = {k: dict(scope=scopes[k]["scope"], observed=v["observed"], status=v["status"],
                        ref="listening.json/" + k) for k, v in scans.items()}
    return reconcile(plan, receipts, folder, claims=claims)


def render(owner, reply):
    if owner == "audit":
        return json.dumps(reply)
    if owner == "restore":
        return ("SELECT CASE WHEN ({condition}) AND {incoming} IS NOT NULL THEN {incoming} "
                "ELSE coalesce({prior}, {fallback}) END AS position").format(**reply)
    fields = {k: reply[k] for k in FIELDS[owner]}
    if owner == "stock":
        fields = preserve({"capacity": ":capacity"}, fields)
    return "SELECT " + ", ".join(f"({v}) AS {k}" for k, v in fields.items())


def public(task):
    if task == "A":
        return [("seat", dict(seat=x), dict(center=int(18 <= x <= 24))) for x in (17, 18, 20, 21, 24, 25)]
    if task == "B":
        return [("stock", dict(capacity=c, sold=s, held=h),
                 dict(capacity=c, available=None if c is None else max(0, c-s-h)))
                for c in (None, 0, 7, 12) for s in (0, 5, 7) for h in (0, 2, 8)]
    if task == "C":
        statuses = dict(pit="bad", deck="ok", wing="unknown", balcony="bad", box="unknown", foyer="ok")
        return [("audit", dict(hall=k), v) for k, v in statuses.items()]
    if task == "D":
        return [("restore", dict(saved=a, cursor=b, same=s, duration=9),
                 dict(position=b if s and b is not None and 0 <= b < 9 else (0 if a is None else a)))
                for a in (None, 0, 4) for b in (-1, 0, 8, 9, None) for s in (0, 1)]
    if task == "R":
        return [("locker", dict(minutes=m), dict(blocks=min(6, (max(0, m-10)+14)//15)))
                for m in (0, 9, 10, 11, 24, 25, 26, 40, 41, 85, 86, 100, 101, 300)]
    if task != "T":
        raise ValueError("unknown task")
    return [(t, dict(frame=s*24+120) if t == "read" else dict(seconds=s),
             dict(frame=s*24+120) if t == "send" else dict(seconds=s))
            for t in ("send", "read", "flow") for s in (2, 0, -2, 30)]
