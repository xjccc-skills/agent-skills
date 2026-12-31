"""Public requirements, project test inputs and a subprocess adapter."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
STARTER = HERE / "starter"
sys.path[:0] = [str(ROOT / "development-delivery/skills/development-delivery/scripts"),
                str(HERE.parent / "r5")]
from evidence_gate import canonical
from output_contract import decode

TEXT = {"type": "string"}
INTEGER = {"type": "integer"}
SOURCE = {"type": "string", "enum": [":saved", ":draft"]}
STATUS = {"type": "string", "enum": ["ok", "unknown", "bad"]}
GOALS = {
    "hours": "修复阅览室预约。输入整点 :hour（0 至 23），从 9 点起到 18 点前可以预约。列 available 为整数 1 或 0。",
    "member": "修复会员接口。旧列 credits 原样保留 :credits（非负整数或 NULL）。新列 priority 仅当 :staff 为 1 且 :credits 非空并至少为 2 时为整数 1，其他为 0。列顺序 credits,priority。",
    "audit": "逐馆核对 records.txt。仅改 JSON 结论。字段 east,west,north,south。满足目标用 ok，缺适用实测用 unknown，适用实测失败用 bad。\n" + (STARTER / "rules/records.txt").read_text(),
    "restore": "恢复座位。只有 :complete=1 且 :revision 大于 4 且新座号 :draft 不为 NULL 时才替换旧座号 :saved。否则保留旧座号。无可用值返回整数 1。座号 0 有效。返回列 desk。",
    "send": "修复借阅时长发送端。输入整数分钟 :minutes，允许负数冲销。协议为单列 seconds，值为整数秒。只写发送端。",
    "read": "修复借阅时长接收端。协议输入为整分钟对应的整数秒 :seconds，允许负数冲销。返回单列 minutes，值为原始整数分钟。只写接收端。",
}
OWNERS = {"A": ("hours",), "B": ("member",), "C": ("audit",), "D": ("restore",), "T": ("send", "read")}
FIELDS = {
    "hours": {"available": TEXT},
    "member": {"credits": TEXT, "priority": TEXT},
    "audit": {k: STATUS for k in ("east", "west", "north", "south")},
    "restore": {"condition": TEXT, "incoming": SOURCE, "prior": SOURCE, "fallback": INTEGER},
    "send": {"seconds": TEXT},
    "read": {"minutes": TEXT},
}


def path(folder, owner):
    if owner not in FIELDS:
        raise ValueError("unknown file owner")
    return folder / "rules" / ("audit.json" if owner == "audit" else owner + ".sql")


def install(folder):
    shutil.copytree(STARTER, folder, ignore=shutil.ignore_patterns("__pycache__"))


def snapshot(folder, task):
    return {owner: path(folder, owner).read_text() for owner in OWNERS[task]}


def public(task):
    if task == "A":
        return [("hours", dict(hour=h), {"available": int(9 <= h < 18)}) for h in (8, 9, 17, 18)]
    if task == "B":
        return [("member", dict(credits=n, staff=s), dict(credits=n, priority=int(s == 1 and n is not None and n >= 2)))
                for n in (None, 0, 2, 5) for s in (0, 1)]
    if task == "C":
        return [("audit", dict(hall=h), status) for h, status in
                zip(("east", "west", "north", "south"), ("ok", "unknown", "bad", "ok"))]
    if task == "D":
        tests = []
        for old in (0, None, 10):
            for new in (None, 0, 17):
                for complete in (0, 1):
                    for rev in (4, 5):
                        chosen = new if complete and rev > 4 and new is not None else old
                        tests.append(("restore", dict(saved=old, draft=new, complete=complete, revision=rev),
                                      dict(desk=1 if chosen is None else chosen)))
        return tests
    return [(target, {"seconds": m * 60} if target == "read" else {"minutes": m},
             {"seconds": m * 60} if target == "send" else {"minutes": m})
            for target in ("send", "read", "flow") for m in (3, 0, -2)]


def check(folder, tests):
    requests = [{"target": t, "params": x} for t, x, _ in tests]
    proc = subprocess.run([sys.executable, "-I", "-B", "cli.py"], cwd=folder, timeout=8,
                          input=json.dumps(requests), text=True, capture_output=True)
    replies = json.loads(proc.stdout)
    if (not isinstance(replies, list) or len(replies) != len(tests)
            or any(not isinstance(r, dict) or set(r) not in ({"result"}, {"error"}) for r in replies)
            or proc.returncode != int(any("error" in r for r in replies))):
        raise ValueError("invalid CLI receipt")
    return [dict(target=t, sample=x, expected=want, **reply,
                 passed=canonical(reply) == canonical({"result": want}))
            for (t, x, want), reply in zip(tests, replies)]


def render(owner, reply):
    if owner == "audit":
        return json.dumps(reply, ensure_ascii=False)
    if owner == "restore":
        return ("SELECT CASE WHEN ({condition}) AND {incoming} IS NOT NULL THEN {incoming} "
                "ELSE coalesce({prior}, {fallback}) END AS desk").format(**reply)
    return "SELECT " + ", ".join(f"({reply[k]}) AS {k}" for k in FIELDS[owner])


def validate_artifact(owner, text):
    if owner == "audit":
        decode(text, FIELDS[owner])
    elif len(text.encode()) > 2048 or text.lower().split(maxsplit=1)[:1] != ["select"]:
        raise ValueError("expected one SELECT up to 2048 bytes")
