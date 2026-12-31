"""One root per model. A missing permission cannot invalidate other models' scores."""
import csv

import campaign30 as campaign
from adapter30 import Unavailable
from paper import ROOT
from records23 import dispatch_lock, load
from report30 import report
from scoring import write_csv


def _individual(run, model):
    cfg = run["common"]
    env = cfg["environment"]
    pinned = dict(env, selected={model: env["selected"][model]})
    if "digests" in env:
        pinned["digests"] = {model: env["digests"][model]}
    return dict(run, common=dict(cfg, models=[model], environment=pinned))


def dispatch(out, run):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("choose a new directory outside the repository")
    out.mkdir(mode=0o700, parents=True)
    rows = []
    for number, model in enumerate(run["common"]["models"], 1):
        folder = out / f"model-{number:03d}"
        campaign.create(folder, _individual(run, model))
        rows.append(dict(model=model, folder=folder.name, state="pending", root=""))
    write_csv(out / "index.csv", rows)
    results = {}
    for row in rows:
        folder = out / row["folder"]
        row["state"] = "interrupted"
        try:
            with dispatch_lock(folder):
                batches = campaign.collect(folder, campaign.index_for(folder), dispatch=True)
                status = report(folder, batches)
                row["root"] = load(folder / "manifest.json")["root"]
                row["state"] = "inspect" if status else "sealed"
        except Unavailable:
            row["state"] = "unavailable"
            print(row["model"], "unavailable, preserved partial evidence")
            continue
        finally:
            write_csv(out / "index.csv", rows)
        for name in ("models", "pairs", "usage", "preflight"):
            path = folder / (name + ".csv")
            if path.is_file():
                with path.open(encoding="utf-8", newline="") as stream:
                    results.setdefault(name, []).extend(csv.DictReader(stream))
                write_csv(out / path.name, results[name])
    print("Per-model status:", out / "index.csv")
    return int(any(row["state"] != "sealed" for row in rows))
