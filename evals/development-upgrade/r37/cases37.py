"""Host-owned callers and literal behavioral expectations for three repair papers."""
from dataclasses import dataclass
from typing import Callable, NamedTuple


class Example(NamedTuple):
    name: str
    args: tuple
    expected: tuple


@dataclass(frozen=True)
class Paper:
    request: str
    contract: str
    caller: Callable
    params: dict[str, str]
    original: dict[str, str]
    correct: dict[str, str]
    equivalent: dict[str, str]
    regressive: dict[str, str]
    example: Example
    fixes: tuple[Example, ...]
    guards: tuple[Example, ...]


# The public caller source and the actual acceptance path are the same functions.
def resume(recorded, issue, batch, journal, queue, limit):
    blocked = {key for owner, key, sent, replied in journal
               if recorded(batch, owner, sent, replied)}
    issued = []
    for key, active in queue:
        if issue(key in blocked, active, len(issued), limit):
            blocked.add(key)
            issued.append(key)
    return tuple(issued)


def apply(finish, accept, account, waiting, saved, shown, events):
    trace = []
    for sender, ticket, final, ok, version, value in events:
        done = finish(account, waiting, sender, ticket, final)
        if done:
            waiting = None
        if accept(done, ok, version, saved):
            saved, shown = version, value
        trace.append((waiting, saved, shown))
    return tuple(trace)


def invoice(merge, charge, default, quantity, edits):
    trace = []
    for present, value, cents, cap in edits:
        quantity = merge(quantity, present, value, default)
        trace.append((quantity, charge(quantity, cents, cap)))
    return tuple(trace)


RESUME = Paper(
    request="请修复异步队列断点续测重复签发的问题，并审查变更是否引入回归。",
    contract="""批次号和任务号是非负整数，各批次可以复用任务号。journal 的每行依次为批次号、任务号、已持久化签发意图、已有回执。后两项是布尔值。两项可以独立留存，历史可以重复、不连续、乱序。
recorded 返回布尔值，判断这一行是否足以阻止当前批次的该任务重发。当前批次只要留下意图或回执就不得重发，只有排队记录的不算签发。
queue 依次给出任务号和启用标记。issue 返回布尔值。只签发已启用、未被阻止且本次尚有名额的任务。只有本次新增签发才占用名额，按队列顺序每个任务最多一次。limit 是本次名额，None 表示无限，0 表示暂停。""",
    caller=resume,
    params={"recorded": "batch owner sent replied", "issue": "blocked active used limit"},
    original={"recorded": "owner == batch and replied",
              "issue": "active and not blocked and (not limit or used < limit)"},
    correct={"recorded": "owner == batch and (sent or replied)",
             "issue": "active and not blocked and (limit is None or used < limit)"},
    equivalent={"recorded": "(replied or sent) and batch == owner",
                "issue": "not (blocked or not active or (limit is not None and used >= limit))"},
    regressive={"recorded": "sent or replied"},
    example=Example("lost_reply", (2, ((2, 7, True, False),), ((7, True), (9, True)), 1), (9,)),
    fixes=(
        Example("noncontiguous", (0, ((0, 90, True, True), (0, 0, True, False)),
                                  ((0, True), (5, True), (90, True), (2, True)), None), (5, 2)),
        Example("duplicate_intent", (3, ((3, 8, False, False), (3, 8, True, False)),
                                     ((8, True), (8, True)), 2), ()),
        Example("paused", (3, (), ((0, True), (9, True)), 0), ()),
        Example("skip_before_budget", (7, ((7, 1, True, False),),
                                       ((1, True), (2, False), (3, True), (4, True), (8, True)), 2), (3, 4)),
        Example("receipt_gap", (5, ((5, 8, False, True), (5, 3, True, False)),
                                ((8, True), (3, True), (0, True), (0, True), (2, True)), 1), (0,)),
    ),
    guards=(
        Example("other_batch", (0, ((1, 4, True, True), (2, 5, True, False)),
                                ((4, True), (5, True)), None), (4, 5)),
        Example("receipt_only", (8, ((8, 0, False, True), (8, 9, True, True)),
                                 ((0, True), (9, True), (6, True)), 1), (6,)),
        Example("not_sent", (9, ((9, 3, False, False),), ((3, False), (3, True), (3, True)), 3), (3,)),
        Example("ordered_limit", (4, (), ((7, True), (9, True), (0, True)), 2), (7, 9)),
        Example("disabled", (0, (), ((0, False), (9, False)), None), ()),
    ),
)

STALE = Paper(
    request="请修复异步回执覆盖新结果的问题，并审查变更是否引入回归。",
    contract="""当前账户 account 只有一份等待中的请求 waiting。请求号可以为 0，None 表示无待处理请求。每条事件依次包含发送账户、请求号、是否终态、是否成功、结果版本、显示值。两个标记为布尔值，其他字段和初始 saved、shown 都是非负整数。
finish 返回布尔值。只有同账户、命中当前待处理请求的终态事件才结束等待，失败或版本过旧也结束。中间进度、其他请求和等待结束后的重复回执不得改变任何状态。
accept 返回布尔值。只有刚结束等待且成功，并且版本严格高于已保存版本的结果才同时更新版本和显示值。每步记录等待号、版本和显示值。""",
    caller=apply,
    params={"finish": "account waiting sender ticket final", "accept": "done ok version saved"},
    original={"finish": "account == sender and final", "accept": "done and ok"},
    correct={"finish": "account == sender and waiting is not None and ticket == waiting and final",
             "accept": "done and ok and version > saved"},
    equivalent={"finish": "final and sender == account and waiting == ticket",
                "accept": "saved < version and ok and done"},
    regressive={"finish": "account == sender and ticket == waiting"},
    example=Example("out_of_order", (7, 2, 8, 30, ((7, 1, True, True, 9, 99), (7, 2, True, True, 10, 40))),
                    ((2, 8, 30), (None, 10, 40))),
    fixes=(
        Example("replayed_final", (0, 0, 4, 9, ((0, 0, True, True, 5, 0), (0, 0, True, True, 6, 8))),
                ((None, 5, 0), (None, 5, 0))),
        Example("stale_version", (5, 8, 10, 12, ((5, 8, True, True, 9, 21),)), ((None, 10, 12),)),
        Example("equal_version", (2, 1, 0, 90, ((2, 1, True, True, 0, 0),)), ((None, 0, 90),)),
        Example("old_failure", (6, 7, 2, 3, ((6, 5, True, False, 8, 0), (6, 7, True, True, 4, 1))),
                ((7, 2, 3), (None, 4, 1))),
        Example("idle", (0, None, 2, 3, ((0, 0, True, True, 8, 10),)), ((None, 2, 3),)),
    ),
    guards=(
        Example("progress", (5, 6, 2, 3, ((5, 6, False, True, 8, 12), (5, 6, True, True, 4, 0))),
                ((6, 2, 3), (None, 4, 0))),
        Example("foreign", (1, 0, 2, 30, ((0, 0, True, True, 4, 9),)), ((0, 2, 30),)),
        Example("failed_final", (1, 8, 3, 2, ((1, 8, True, False, 5, 9),)), ((None, 3, 2),)),
        Example("first_save", (0, 0, 0, 0, ((0, 0, True, True, 1, 8),)), ((None, 1, 8),)),
        Example("progress_failure", (3, 4, 1, 5, ((3, 4, False, False, 2, 9), (3, 4, True, False, 3, 0))),
                ((4, 1, 5), (None, 1, 5))),
    ),
)

ZERO = Paper(
    request="请修复计费数量和金额上限中零值丢失的问题，并审查变更是否引入回归。",
    contract="""逐条应用购物车局部更新。每条记录依次为数量字段是否存在、数量字段值、单价（分）、该次金额上限（分）。存在标记为布尔值。默认数量、初始数量、单价都是非负整数，数量字段值和金额上限还可为 None。
merge 返回本次更新后的整数数量。字段缺失时保留上一数量，即使解析器在 value 中留下占位数字也不采纳。字段存在但值为 None 时恢复默认数量。显式 0 必须保留。新数量成为下一条更新的基础。
charge 返回整数分，按更新后的数量与单价相乘，再应用本次金额上限。None 表示不限，0 表示封顶为 0。封顶不改变数量。金额可能超出浮点数能精确表示的范围。""",
    caller=invoice,
    params={"merge": "old present value default", "charge": "quantity cents cap"},
    original={"merge": "(value or old) if present else old",
              "charge": "min(quantity * cents, cap) if cap else quantity * cents"},
    correct={"merge": "old if not present else default if value is None else value",
             "charge": "quantity * cents if cap is None else min(quantity * cents, cap)"},
    equivalent={"merge": "(value if value is not None else default) if present else old",
                "charge": "cap if cap is not None and quantity * cents > cap else quantity * cents"},
    regressive={"charge": "0 if cap == 0 else quantity * cents"},
    example=Example("clear_quantity", (2, 4, ((True, 0, 90, None), (False, None, 20, 8))), ((0, 0), (0, 0))),
    fixes=(
        Example("explicit_null", (7, 3, ((True, None, 11, None), (False, 99, 2, None))), ((7, 77), (7, 14))),
        Example("zero_default", (0, 1, ((True, None, 8, None),)), ((0, 0),)),
        Example("zero_cap", (2, 3, ((False, None, 50, 0), (False, None, 50, None))), ((3, 0), (3, 150))),
        Example("zero_then_reset", (3, 8, ((True, 0, 10, 6), (True, None, 20, 0))), ((0, 0), (3, 0))),
        Example("updated_zero", (4, 3, ((True, 5, 4, None), (True, 0, 8, None), (False, 8, 6, None))),
                ((5, 20), (0, 0), (0, 0))),
    ),
    guards=(
        Example("missing", (3, 5, ((False, 0, 7, None), (False, 4, 8, None))), ((5, 35), (5, 40))),
        Example("cap_keeps_quantity", (4, 2, ((True, 9, 10, 50), (False, None, 10, None))), ((9, 50), (9, 90))),
        Example("free", (5, 1, ((True, 7, 0, 4),)), ((7, 0),)),
        Example("large", (0, 0, ((True, 9007199254740993, 3, None),)), ((9007199254740993, 27021597764222979),)),
        Example("below_cap", (0, 8, ((True, 3, 5, 20), (True, 2, 7, 14))), ((3, 15), (2, 14))),
    ),
)

PAPERS = {"resume": RESUME, "stale": STALE, "zero": ZERO}
