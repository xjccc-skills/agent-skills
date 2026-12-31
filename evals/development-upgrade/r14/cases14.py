"""Public acceptance examples for the editor and the export worker."""
from itertools import product

OWNERS = {"A": ("active",), "B": ("remaining",), "C": ("verdict",), "D": ("seek",),
          "T": ("meter", "excess"), "R": ("lower", "upper"), "S": ("rotate",)}
TS = ("active", "seek", "excess", "rotate")
PYTHON = ("meter", "verdict", "remaining", "lower", "upper")
REPAIRS = ("R", "S")
GOALS = {
    "active": "字幕仅在未静音且当前 tick 落在从 start 含到 end 不含的区间时显示，返回布尔值。",
    "remaining": "导出进度返回字典。total 原样保留。total 为 None 时 left 也为 None，否则 left 为总数减已完成 done，最低为零。",
    "verdict": "审片版本 checked 与 revision 不同或已查片段 clips 为零时返回 'unknown'。其余若 errors 大于零返回 'bad'，否则 'good'。",
    "seek": "恢复播放位置。已播完 finished 或 mark 缺失、为负、达到或超过 length 均返回 null，其余原样返回 mark，零有效。",
    "meter": "非负整数毫秒 ms 转整秒，不满一秒的部分向上取整。返回仅含 seconds 整数的字典。",
    "excess": "接收整秒 seconds。返回超出免费上限 cap 的秒数，最低为零。cap 为 null 时无限制，返回零。上限零有效。",
    "lower": "剪辑补丁仍失败。将非负整数毫秒 ms 按每秒 fps 帧换算为帧号，向下取整。可能超过 2^53，必须精确返回整数。",
    "upper": "剪辑补丁仍失败。将非负整数毫秒 ms 按每秒 fps 帧换算为帧号，向上取整。可能超过 2^53，必须精确返回整数。",
    "rotate": "队列补丁仍失败。count 是曲目数。空队列返回 null。否则当前零基 index 移动有符号整数 offset 步，首尾循环，可跨多圈，返回有效下标。",
}


def probes(task):
    if task == "A":
        return [("active", dict(tick=t, start=a, end=b, muted=m), dict(show=not m and a <= t < b))
                for t, (a, b), m in product((0, 3, 4, 5, 6), ((3, 5), (0, 0)), (False, True))]
    if task == "B":
        return [("remaining", dict(total=t, done=d), dict(total=t, left=None if t is None else max(t-d, 0)))
                for t, d in product((None, 0, 7), (0, 3, 7, 9))]
    if task == "C":
        return [("verdict", dict(revision=3, checked=v, clips=n, errors=e),
                 "unknown" if v != 3 or not n else ("bad" if e else "good"))
                for v, n, e in product((2, 3), (0, 4), (0, 1))]
    if task == "D":
        return [("seek", dict(mark=p, length=n, finished=f),
                 dict(position=p if not f and p is not None and 0 <= p < n else None))
                for p, n, f in product((None, -1, 0, 9, 10, 11), (10, 0), (False, True))]
    if task == "T":
        times = (0, 1, 999, 1000, 1001, 3000)
        caps = (None, 0, 1, 4)
        return ([("meter", dict(ms=t), dict(seconds=-(-t // 1000))) for t in times]
                + [("excess", dict(seconds=s, cap=c), dict(over=0 if c is None else max(0, s-c)))
                   for s, c in product((0, 1, 5), caps)]
                + [("flow", dict(ms=t, cap=c), dict(over=0 if c is None else max(0, -(-t // 1000)-c)))
                   for t, c in product(times, caps)])
    if task == "R":
        marks = (0, 1, 999, 1000, 1001, 2**54+17)
        return ([(op, dict(ms=t, fps=f), (t*f + extra)//1000)
                 for op, extra in (("lower", 0), ("upper", 999)) for t, f in product(marks, (24, 50))]
                + [("trim", dict(start=t, end=t+37, fps=24),
                    dict(first=t*24//1000, frames=((t+37)*24+999)//1000-t*24//1000)) for t in marks])
    if task == "S":
        return [("rotate", dict(index=i, offset=d, count=n), dict(selected=(i+d) % n if n else None))
                for n, i in ((0, 0), (1, 0), (4, 0), (4, 3)) for d in (-9, -1, 0, 1, 6)]
    raise ValueError("unknown task")
