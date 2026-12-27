"""Bind each paper and all permitted follow-up guidance before sending a trial."""
import csv
import re
import secrets
import sys
from pathlib import Path

import selection

HERE = Path(__file__).resolve().parent
R21 = HERE.parent / "r21"
sys.path.insert(0, str(R21))

from protocol import FORMAT, INTRO, ORDERS, ROOT, R20, SKILLS, decode, digest, encode, queue, save, validate_names

BASE = "547e04bbaf1c7659a8f838dff64f2ac80ffdedc7"
SNAPSHOT = R21 / "results/guides"
SIZES = {"review": 5, "money": 4, "async": 4, "db": 4, "repo": 4, "proof": 3}
TASKS = [topic + str(n) for topic, count in SIZES.items() for n in range(1, count + 1)]
SUITES = {"pilot": [t + "1" for t in SIZES], "full": TASKS, "routing": list(selection.REQUESTS)}
DELIVERY, CLEAN, TEAM = SKILLS
REPAIRS = ((DELIVERY, None), (CLEAN, None))
# Same visible work selects the same *roles* on both sides. Every repository
# case in this round has independently verifiable sender and receiver contracts.
ROUTES = {
    "review": ((CLEAN, None), (CLEAN, "regressions")),
    "proof": ((DELIVERY, None), (DELIVERY, "decisions")),
    "money": (*REPAIRS, (DELIVERY, "invariants")),
    "async": (*REPAIRS, (DELIVERY, "state-and-effects")),
    "db": (*REPAIRS, (DELIVERY, "compatibility-and-recovery")),
    "repo": (*REPAIRS, (TEAM, None), (TEAM, "integration")),
    "route": tuple((skill, None) for skill in SKILLS),
}
RECHECK = ROOT / DELIVERY / "skills" / DELIVERY / "references/recheck.md"


def topic(task):
    return task.rstrip("0123456789")


def guides(task, arm):
    if arm == "A":
        return []
    docs = ROUTES[topic(task)]
    if arm == "B":
        return [SNAPSHOT / f"{ref or skill}.md" for skill, ref in docs]
    return [ROOT / skill / "skills" / skill / (f"references/{ref}.md" if ref else "SKILL.md")
            for skill, ref in docs]


def material(task, arm):
    docs = guides(task, arm)
    guide = "\n\n".join(path.read_text(encoding="utf-8").strip() for path in docs)
    question = (selection.question(task) if task in selection.REQUESTS else
                (HERE / "cases" / f"{task}.md").read_text(encoding="utf-8").strip())
    prompt = "\n\n".join(filter(None, (INTRO, guide, question, FORMAT))) + "\n"
    return prompt, dict(files=[p.relative_to(ROOT).as_posix() for p in docs],
                        guide_bytes=len(guide.encode()), sha256=digest(prompt.encode()))


def schedule(config):
    models = validate_names(config["models"])
    tasks, repeats, seed = config["tasks"], config["repeats"], config["seed"]
    if (not isinstance(tasks, list) or not tasks or len(set(tasks)) != len(tasks) or
            not (set(tasks) <= set(TASKS) or set(tasks) <= selection.REQUESTS.keys())):
        raise ValueError("choose distinct questions from one study")
    if type(repeats) is not int or repeats < 1 or not re.fullmatch("[a-f0-9]{16}", seed):
        raise ValueError("invalid repeat count or seed")
    for i, model in enumerate(models):
        for j, task in enumerate(tasks):
            start = (int(seed, 16) + i + j) % 6
            for k in range(repeats):
                direction = (start // 3 + k // 3) % 2
                order = ORDERS[direction * 3 + (start + k) % 3]
                for position, arm in enumerate(order, 1):
                    yield dict(model=model, task=task, repeat=k + 1, arm=arm, position=position)


def plan_for(config):
    if (config["host"] not in ("manual", "codex", "ollama", "command")
            or type(config["retry"]) is not bool or config["host"] == "manual" and config["retry"]):
        raise ValueError("invalid host or retry setting")
    trials = list(schedule(config))
    routing = config["tasks"][0] in selection.REQUESTS
    if routing and config["retry"]:
        raise ValueError("routing is single attempt only")
    papers = {t + a: material(t, a) for t in config["tasks"] for a in "ABC"}
    binding = digest(encode(config).encode())
    for row in trials:
        row["id"] = digest((binding + encode(row)).encode())[:16]
        row["sha256"] = papers[row["task"] + row["arm"]][1]["sha256"]
    if len({r["id"] for r in trials}) != len(trials):
        raise ValueError("duplicate trial")
    sources = {p.relative_to(ROOT).as_posix(): digest(p.read_bytes())
               for directory in (R20, R21, HERE) for p in directory.glob("*.py") if not p.name.startswith("test_")}
    if config["retry"]:
        sources[RECHECK.relative_to(ROOT).as_posix()] = digest(RECHECK.read_bytes())
    plan = dict(config=config, stable=BASE, study="routing" if routing else "development",
                sources=sources, trials=trials, materials={k: v[1] for k, v in papers.items()})
    return dict(plan, fingerprint=digest(encode(plan).encode())), papers


def prepare(out, models, tasks, repeats, host="manual", retry=False, effort=None, environment=None):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("choose a new directory outside the checkout")
    plan, papers = plan_for(dict(models=models, tasks=tasks, repeats=repeats, host=host,
                                 retry=retry, effort=effort, environment=environment, seed=secrets.token_hex(8)))
    out.mkdir(parents=True)
    for folder in ("papers", "answers", "receipts"):
        (out / folder).mkdir()
    for row in plan["trials"]:
        (out / "papers" / (row["id"] + ".md")).write_bytes(papers[row["task"] + row["arm"]][0].encode())
    with (out / "queue.csv").open("w", encoding="utf-8", newline="") as file:
        csv.writer(file).writerows(queue(plan))
    save(out / "plan.json", plan)
    return plan


def verify(out):
    plan = decode((out / "plan.json").read_text(encoding="utf-8"))
    cfg = plan["config"]
    if (type(cfg["repeats"]) is not int or
            len(plan["trials"]) != len(cfg["models"]) * len(cfg["tasks"]) * cfg["repeats"] * 3):
        raise ValueError("incomplete matrix")
    expected, _ = plan_for(cfg)
    if encode(expected) != encode(plan):
        raise ValueError("plan, materials, sources or schedule changed")
    with (out / "queue.csv").open(encoding="utf-8", newline="") as file:
        if list(csv.reader(file)) != list(queue(plan)):
            raise ValueError("dispatch queue changed")
    for row in plan["trials"]:
        if digest((out / "papers" / (row["id"] + ".md")).read_bytes()) != row["sha256"]:
            raise ValueError("changed paper")
    return plan
