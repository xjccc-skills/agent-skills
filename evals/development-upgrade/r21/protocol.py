"""Freeze the skills selected from the visible work, the papers and their order."""
import csv
import re
import secrets
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
R20 = HERE.parent / "r20"
sys.path.insert(0, str(R20))

from paper import FORMAT, INTRO, ORDERS, ROOT, SKILLS, STABLE, decode, digest, encode, queue, save, validate_names

SIZES = {"review": 4, "money": 4, "async": 3, "db": 3, "repo": 3, "proof": 3}
TASKS = [topic + str(n) for topic, count in SIZES.items() for n in range(1, count + 1)]
PILOT = [topic + "1" for topic in SIZES]
DELIVERY, CLEAN, TEAM = SKILLS
REPAIRS = ((DELIVERY, None), (CLEAN, None))
# A review and a readiness decision are read-only. Only the first repository
# repair needs independent checks of emitted messages and feedback across modules.
ROUTES = {
    "review": ((CLEAN, None), (CLEAN, "regressions")),
    "proof": ((DELIVERY, None), (DELIVERY, "decisions")),
    "money": (*REPAIRS, (DELIVERY, "invariants")),
    "async": (*REPAIRS, (DELIVERY, "state-and-effects")),
    "db": (*REPAIRS, (DELIVERY, "compatibility-and-recovery")),
    "repo1": (*REPAIRS, (TEAM, None), (TEAM, "integration")),
    "repo2": REPAIRS,
    "repo3": (*REPAIRS, (DELIVERY, "recheck")),
}


def guides(task, arm):
    if arm == "A":
        return []
    if arm == "B":
        return [R20 / "stable" / f"{skill}.md" for skill in SKILLS]
    route = ROUTES[task if task.startswith("repo") else task[:-1]]
    return [ROOT / skill / "skills" / skill / (f"references/{ref}.md" if ref else "SKILL.md")
            for skill, ref in route]


def material(task, arm):
    docs = guides(task, arm)
    guide = "\n\n".join(path.read_text(encoding="utf-8").strip() for path in docs)
    question = (HERE / "cases" / f"{task}.md").read_text(encoding="utf-8").strip()
    prompt = "\n\n".join(filter(None, (INTRO, guide, question, FORMAT))) + "\n"
    return prompt, dict(files=[p.relative_to(ROOT).as_posix() for p in docs],
                        guide_bytes=len(guide.encode()), sha256=digest(prompt.encode()))


def schedule(models, tasks, repeats, seed):
    validate_names(models)
    if not isinstance(tasks, list) or not tasks or any(t not in TASKS for t in tasks) or len(set(tasks)) != len(tasks):
        raise ValueError("choose distinct tasks")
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
    trials = list(schedule(config["models"], config["tasks"], config["repeats"], config["seed"]))
    papers = {t + a: material(t, a) for t in config["tasks"] for a in "ABC"}
    binding = digest(encode(config).encode())
    for row in trials:
        row["id"] = digest((binding + encode(row)).encode())[:16]
        row["sha256"] = papers[row["task"] + row["arm"]][1]["sha256"]
    if len({r["id"] for r in trials}) != len(trials):
        raise ValueError("duplicate trial")
    sources = {p.relative_to(ROOT).as_posix(): digest(p.read_bytes())
               for directory in (R20, HERE) for p in directory.glob("*.py") if not p.name.startswith("test_")}
    plan = dict(config=config, stable=STABLE, sources=sources, trials=trials,
                materials={key: item[1] for key, item in papers.items()})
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
