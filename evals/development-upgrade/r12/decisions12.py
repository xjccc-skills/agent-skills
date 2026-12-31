"""Bounded project adapters. Only the worker and public project checks select values."""
from theater12 import render

DOMAINS = {
    "seat": dict(origin=["0", "20", "21", "22"], radius=["1", "2", "3", "4"],
                 comparison=["<", "<=", ">=", ">"]),
    "stock": dict(sold=["+", "-", "ignore"], held=["ignore", "-", "+"],
                  negative=["keep", "zero"], missing=["null", "zero"]),
    "restore": dict(same=["0", "1"], lower=[">", ">="], upper=["<", "<="],
                    use=[":cursor", ":saved"], keep=[":cursor", ":saved"], fallback=["-1", "0", "1"]),
    "locker": dict(free=["0", "5", "10", "15"], length=["10", "15", "30"],
                   rounding=["up", "down"], cap=["4", "5", "6", "8"]),
}
for endpoint in ("send", "read"):
    DOMAINS[endpoint] = dict(scale=["20", "24", "25", "30"], bias=["0", "60", "120", "150"],
                             direction=["decode", "encode"])

HELP = {
    "seat": "origin 为中心座号，radius 为距离，comparison 为距离和半径间的运算符。",
    "stock": "从容量开始，sold 和 held 分别选加、减或忽略。negative 选择负数处理，missing 选未知容量的结果。",
    "restore": "same 为允许更新时的标志值。lower 比较游标与零，upper 比较游标与总时长。use 选更新来源，keep 选保留来源，fallback 选默认值。",
    "locker": "free 选免费分钟，length 选每段分钟，rounding 选取整方向，cap 选段数上限。",
    "send": "scale 为每秒帧数，bias 为零秒帧号，direction 选 encode 秒转帧或 decode 帧转秒。",
    "read": "scale 为每秒帧数，bias 为零秒帧号，direction 选 encode 秒转帧或 decode 帧转秒。",
}


def fields(owner):
    return {k: {"type": "string", "enum": v} for k, v in DOMAINS[owner].items()}


def compile_rule(owner, choice):
    domains = DOMAINS[owner]
    if choice.keys() != domains.keys() or any(choice[k] not in v for k, v in domains.items()):
        raise ValueError("invalid decision")
    if owner == "seat":
        expr = "abs(:seat - {origin}) {comparison} {radius}".format(**choice)
        return render(owner, {"center": expr})
    if owner == "stock":
        expr = ":capacity" + "".join(f" {choice[k]} :{k}" for k in ("sold", "held") if choice[k] != "ignore")
        if choice["negative"] == "zero":
            expr = f"CASE WHEN {expr} < 0 THEN 0 ELSE {expr} END"
        if choice["missing"] == "zero":
            expr = f"coalesce({expr}, 0)"
        return render(owner, {"available": expr})
    if owner == "restore":
        condition = ":same={same} AND :cursor {lower} 0 AND :cursor {upper} :duration".format(**choice)
        return render(owner, dict(condition=condition, incoming=choice["use"], prior=choice["keep"],
                                  fallback=int(choice["fallback"])))
    if owner == "locker":
        offset = int(choice["length"]) - 1 if choice["rounding"] == "up" else 0
        n = "(:minutes - {free} + {offset}) / {length}".format(offset=offset, **choice)
        expr = f"CASE WHEN :minutes <= {choice['free']} THEN 0 WHEN {n} > {choice['cap']} THEN {choice['cap']} ELSE {n} END"
        return render(owner, {"blocks": expr})
    source, dest = ("seconds", "frame") if owner == "send" else ("frame", "seconds")
    expr = ":{src} * {scale} + {bias}" if choice["direction"] == "encode" else "(:{src} - {bias}) / {scale}"
    return render(owner, {dest: expr.format(src=source, **choice)})
