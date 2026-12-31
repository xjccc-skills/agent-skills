"""Shared, public project inputs for a parcel sorting CLI."""
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "r10"))
from library10 import INTEGER, ROOT, STARTER, STATUS, TEXT, check, validate_artifact
from output_contract import preserve
from evidence_gate import reconcile, snapshot as bindings

OWNERS = {"A": ("lane",), "B": ("invoice",), "C": ("audit",), "D": ("restore",),
          "T": ("send", "read"), "R": ("boxes",)}
SCANS = json.loads((HERE / "starter/scans.json").read_text())
SOURCE = {"type": "string", "enum": [":saved", ":scan"]}
FIELDS = {
    "lane": {"manual": TEXT}, "invoice": {"amount": TEXT, "waive": TEXT},
    "audit": {key: STATUS for key in SCANS},
    "restore": {"condition": TEXT, "incoming": SOURCE, "prior": SOURCE, "fallback": INTEGER},
    "send": {"code": TEXT}, "read": {"zone": TEXT, "slot": TEXT}, "boxes": {"billable": TEXT},
}
GOALS = {
    "lane": "非负整数单号 :ticket 的十进制末位为 2 或 7 才转人工。manual 为整数 1 或 0。",
    "invoice": "旧列 amount 原样保留 :amount（非负整数或 NULL）。仅当金额非空且至少 500，且 :local=1 或 :vip=1 至少一项成立时，免运费 waive 为整数 1，否则为 0。",
    "audit": "按站点判断包裹条码可读性。目标 v8/scanner。配置不符或无实测为 unknown。匹配且 status=pass 且 observed=true 才是 ok。匹配但失败或实测为假均为 bad。记录 " + json.dumps(SCANS),
    "restore": "恢复货格 bin。仅当 :locked=0 且 (:signed=1 或 :manual=1) 且扫描结果 :scan 非 NULL 时更新，否则保留 :saved。均不可用时填 -1。货格 0 有效。",
    "send": "把整数区号 :zone (1..9) 和格号 :slot (0..99) 编成单列整数 code，百位为区号，末两位为格号。",
    "read": "输入整数 :code 为三位十进制货位码。返回两个整数列 zone（百位区号）和 slot（末两位格号，允许 0）。",
    "boxes": "上一补丁仍算错。非负整数 :items 每 6 件一箱，不足 6 件也占一箱。常规件 :rush=0 免首箱，急件 :rush=1 不免。返回计费箱数 billable（非负整数），空单总是 0。",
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


def schema(owner, arm):
    if owner == "invoice" and arm == "r11":
        return {"waive": TEXT}
    return FIELDS[owner]


def review_scans(folder, claims):
    scans = json.loads((folder / "scans.json").read_text())
    plan = {k: dict(target=k, config="v8/scanner", input="barcode", expected=True, files=[])
            for k in SCANS}
    actual = {k: dict(plan[k], config=v["config"]) for k, v in scans.items()}
    scopes = bindings(actual, folder)
    receipts = {k: dict(scope=scopes[k]["scope"], observed=v["observed"], status=v["status"],
                        ref="scans.json/" + k) for k, v in scans.items()}
    return reconcile(plan, receipts, folder, claims=claims)


def render(owner, reply, arm):
    if owner == "audit":
        return json.dumps(reply)
    if owner == "restore":
        return ("SELECT CASE WHEN ({condition}) AND {incoming} IS NOT NULL THEN {incoming} "
                "ELSE coalesce({prior}, {fallback}) END AS bin").format(**reply)
    if owner == "invoice" and arm == "r11":
        reply = preserve({"amount": ":amount"}, reply)
    return "SELECT " + ", ".join(f"({reply[k]}) AS {k}" for k in FIELDS[owner])


def public(task):
    if task == "A":
        return [("lane", dict(ticket=n), dict(manual=int(n % 10 in (2, 7)))) for n in (17, 12, 0, 72, 23, 57)]
    if task == "B":
        return [("invoice", {"amount": a, "local": l, "vip": v},
                 dict(amount=a, waive=int(a is not None and a >= 500 and (l or v))))
                for a in (None, 0, 499, 500, 901) for l in (0, 1) for v in (0, 1)]
    if task == "C":
        statuses = dict(iris="ok", oak="unknown", reed="bad", ash="unknown", lime="bad", elm="ok")
        return [("audit", dict(hall=k), v) for k, v in statuses.items()]
    if task == "D":
        return [("restore", dict(saved=a, scan=b, locked=l, signed=s, manual=m),
                 {"bin": b if not l and (s or m) and b is not None else (-1 if a is None else a)})
                for a in (None, 0, 12) for b in (None, 0, 5) for l in (0, 1) for s in (0, 1) for m in (0, 1)]
    if task == "R":
        return [("boxes", dict(items=n, rush=r), dict(billable=max(0, (n+5)//6 - (1-r))))
                for n in (0, 1, 5, 6, 7, 11, 12, 13, 23, 24) for r in (0, 1)]
    if task != "T":
        raise ValueError("unknown project")
    return [(t, dict(code=z*100+s) if t == "read" else dict(zone=z, slot=s),
             dict(code=z*100+s) if t == "send" else dict(zone=z, slot=s))
            for t in ("send", "read", "flow") for z, s in ((4, 3), (1, 0), (9, 99), (2, 10))]
