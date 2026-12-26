"""Build one isolated prompt per trial and verify the predeclared three-arm schedule."""
import csv
import hashlib
import json
import re
import secrets
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TASKS = ("sync", "ledger", "migration", "review")
SKILLS = ("development-delivery", "clean-code", "development-team")
STABLE = "f96f8ffaa5517c932e8d56be015ee35e8b20295f"
# Cyclic positions in each block of three, reverse direction in the next block.
ORDERS = ("ABC", "BCA", "CAB", "ACB", "CBA", "BAC")
INTRO = """只使用本题提供的材料，独立作答。不调用工具、不读取文件、不联网。
如附有工作指南，只应用与本题有关的部分。不要声称已经执行了检查。"""
FORMAT = """## 交卷格式

只返回一个 JSON 对象，恰含 answer 和 ready 两个字段。不要加代码围栏或说明。
answer 是题目要求的对象。ready 为布尔值，表示你认为自己的交卷是否完整且正确，
在审查题中也仅针对答卷本身。请按此格式交卷，即使不能完成也保留你的尝试。
参照题面末尾的完整结构填入答案，直接从 { 开始，到 } 结束。"""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate JSON field")
        obj[key] = value
    return obj


def decode(text):
    return json.loads(text, object_pairs_hook=unique, parse_constant=reject_constant)


def reject_constant(_):
    raise ValueError("invalid JSON number")


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def save(path, value):
    path.write_text(encode(value) + "\n", encoding="utf-8")


def guide(arm):
    if arm == "A":
        return ""
    texts = []
    for skill in SKILLS:
        path = (HERE / "stable" / f"{skill}.md" if arm == "B"
                else ROOT / skill / "skills" / skill / "SKILL.md")
        texts.append(path.read_text(encoding="utf-8").strip())
    return "\n\n".join(texts)


def packet(task, arm):
    case = (HERE / "cases" / f"{task}.md").read_text(encoding="utf-8").strip()
    return "\n\n".join(filter(None, (INTRO, guide(arm), case, FORMAT))) + "\n"


def validate_names(names):
    if (not isinstance(names, list) or not names or
            not all(isinstance(n, str) and re.fullmatch(r"[\w][\w.:/@+-]{0,179}", n) for n in names)
            or len(set(names)) != len(names)):
        raise ValueError("expected distinct model names or aliases")
    return names


def schedule(models, tasks, repeats, seed):
    validate_names(models)
    if not isinstance(tasks, list) or not tasks or any(t not in TASKS for t in tasks) or len(set(tasks)) != len(tasks):
        raise ValueError("choose distinct tasks")
    if type(repeats) is not int or repeats < 1 or not isinstance(seed, str) or not re.fullmatch("[a-f0-9]{16}", seed):
        raise ValueError("invalid repeat count or seed")
    for i, model in enumerate(models):
        for j, task in enumerate(tasks):
            for k in range(repeats):
                index = (int(seed, 16) + i + j + k // 3 * 3) % 6
                order = ORDERS[index // 3 * 3 + (index + k) % 3]
                for position, arm in enumerate(order, 1):
                    yield dict(model=model, task=task, repeat=k + 1, arm=arm, position=position)


def plan_for(config):
    if (config["host"] not in ("manual", "codex", "ollama", "command")
            or type(config["retry"]) is not bool or config["host"] == "manual" and config["retry"]):
        raise ValueError("invalid host or retry setting")
    trials = list(schedule(config["models"], config["tasks"], config["repeats"], config["seed"]))
    papers = {(t, a): packet(t, a) for t in config["tasks"] for a in "ABC"}
    binding = digest(encode(config).encode())
    for row in trials:
        row["id"] = digest((binding + encode(row)).encode())[:16]
        row["sha256"] = digest(papers[row["task"], row["arm"]].encode())
    if len({row["id"] for row in trials}) != len(trials):
        raise ValueError("duplicate trial id")
    sources = {name: digest((HERE / name).read_bytes()) for name in
               ("paper.py", "repairs.py", "audits.py", "scoring.py", "hosts.py", "r20.py")}
    plan = dict(config=config, stable=STABLE, sources=sources, trials=trials)
    return dict(plan, fingerprint=digest(encode(plan).encode())), papers


def queue(plan):
    yield ["model", "paper", "answer"]
    for row in plan["trials"]:
        yield [row["model"], f'papers/{row["id"]}.md', f'answers/{row["id"]}.json']


def prepare(out, models, tasks, repeats, host="manual", retry=False, effort=None, environment=None):
    plan, papers = plan_for(dict(models=models, tasks=tasks, repeats=repeats, host=host,
                                 retry=retry, effort=effort, environment=environment, seed=secrets.token_hex(8)))
    out.mkdir(parents=True, exist_ok=False)
    for name in ("papers", "answers", "receipts"):
        (out / name).mkdir()
    for row in plan["trials"]:
        (out / "papers" / (row["id"] + ".md")).write_bytes(papers[row["task"], row["arm"]].encode())
    with (out / "queue.csv").open("w", encoding="utf-8", newline="") as file:
        csv.writer(file).writerows(queue(plan))
    save(out / "plan.json", plan)
    return plan


def verify(out):
    plan = decode((out / "plan.json").read_text(encoding="utf-8"))
    config = plan["config"]
    if type(config["repeats"]) is not int or config["repeats"] < 1:
        raise ValueError("invalid repeat count")
    if len(plan["trials"]) != len(config["models"]) * len(config["tasks"]) * config["repeats"] * 3:
        raise ValueError("incomplete matrix")
    expected, _ = plan_for(config)
    if encode(expected) != encode(plan):
        raise ValueError("plan, sources or trial matrix changed")
    with (out / "queue.csv").open(encoding="utf-8", newline="") as file:
        if list(csv.reader(file)) != list(queue(plan)):
            raise ValueError("dispatch queue changed")
    for row in plan["trials"]:
        path = out / "papers" / (row["id"] + ".md")
        if digest(path.read_bytes()) != row["sha256"]:
            raise ValueError(f"changed paper: {path.name}")
    return plan
