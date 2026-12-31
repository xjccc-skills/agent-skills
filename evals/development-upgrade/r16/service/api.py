from credit import credit
from reward import reward
from snapshot import snapshot
from overdue import overdue
from charge import charge
from locate import locate


def dispatch(op, **data):
    if op == "reading":
        active = credit(data["minutes"], data["idle"])
        return {"active": active, "points": reward(active, data["bonus"])}
    if op == "returnBook":
        days = overdue(data["due"], data["actual"], data["grace"])
        return {"days": days, "cost": charge(days, data["waived"])}
    methods = {"credit": credit, "reward": reward, "snapshot": snapshot, "overdue": overdue,
               "charge": charge, "locate": locate}
    return methods[op](**data)
