"""One local experiment, separate stage seals, no retries on ambiguous delivery."""
import os
from zipfile import ZipFile, ZIP_DEFLATED

import materials29 as m
import adapter28
from paper import ROOT, digest, encode, save
from records23 import check_seal, dispatch_lock, load
from r21 import publish
from r28 import replay
from materials27 import queue as anonymous_queue
from trials28 import trial
from scoring import write_csv
from preflight29 import diagnose
from report29 import deliver, summarize, usage

FOLDERS = ("answers", "issued", "papers", "receipts")


def create(out, run):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("choose a new directory outside the repository")
    out.mkdir(parents=True, mode=0o700)
    fingerprints = {}
    for cfg in m.stages(run):
        plan, _, papers = m.build(cfg)
        folder = out / cfg["stage"]
        for name in FOLDERS:
            (folder / name).mkdir(parents=True)
        for key, paper in papers.items():
            (folder / "papers" / (key + ".md")).write_bytes(paper.text.encode())
        # Queue contains only anonymous trial paths. Its exact bytes are checked on resume.
        (folder / "queue.csv").write_bytes(queue(plan))
        save(folder / "plan.json", plan)
        fingerprints[cfg["stage"]] = plan["fingerprint"]
    index = dict(version=29, run=run, fingerprints=fingerprints)
    save(out / "campaign.json", index)
    return index


def queue(plan):
    return "".join(",".join(row) + "\n" for row in anonymous_queue(plan)).encode()


def verified(folder, cfg, fingerprint):
    plan, book, papers = m.build(cfg)
    if (plan["fingerprint"] != fingerprint or encode(load(folder / "plan.json")) != encode(plan)
            or (folder / "queue.csv").read_bytes() != queue(plan)):
        raise ValueError("campaign source, plan or queue changed")
    for key, paper in papers.items():
        if (folder / "papers" / (key + ".md")).read_bytes() != paper.text.encode():
            raise ValueError("changed blind paper")
    return plan, book, papers


def index_for(out):
    if out.resolve().is_relative_to(ROOT):
        raise ValueError("invalid results directory")
    index = load(out / "campaign.json")
    run = index["run"]
    if index["version"] != 29 or set(index["fingerprints"]) != {c["stage"] for c in m.stages(run)}:
        raise ValueError("unexpected campaign stages")
    return index


def rows_for(folder, plan, book, papers):
    rows = replay(folder, plan, book, papers)
    for row in rows:
        if row["mode"] == "demand" and row["arm"] == "V":
            row["level"] = book.choice(row).level
    return rows


def progress(out):
    index = index_for(out)
    roots = {}
    for cfg in m.stages(index["run"]):
        stage = cfg["stage"]
        folder = out / stage
        data = verified(folder, cfg, index["fingerprints"][stage])
        if (folder / "manifest.json").exists():
            roots[stage] = check_seal(folder, data[0])["root"]
        rows = rows_for(folder, *data)
        for model in cfg["models"]:
            group = [r for r in rows if r["model"] == model]
            print(stage, model, "sealed" if stage in roots else "open",
                  *(f"{k}={sum(r[k] for r in group)}" for k in
                    ("unissued", "first_unknown", "retry_unknown", "first_sent", "retry_sent")))
    if (out / "manifest.json").exists():
        verify_root(out, index, roots)


def issue(folder, plan, book, papers):
    """One marker covers both phases. Losing either receipt can never trigger a resend."""
    def ask(row, phase, paper):
        return adapter28.record(folder, plan, book, row, phase, paper)

    for row in plan["trials"]:
        if row["reuse_of"]:
            continue
        try:
            (folder / "issued" / row["id"]).touch(exist_ok=False)
        except FileExistsError:
            continue
        print(folder.name, row["model"], row["id"], flush=True)
        trial(book, row, papers[row["id"]], ask)


def verify_root(out, index, roots, expected=None, *, finish=False):
    manifest = dict(stages=roots, root=digest(encode([index, roots]).encode()))
    if expected is not None and expected != manifest["root"]:
        raise ValueError("independent root mismatch")
    target = out / "manifest.json"
    if finish:
        publish(target, (encode(manifest) + "\n").encode())
    elif load(target) != manifest:
        raise ValueError("campaign seal mismatch")
    return manifest["root"]


def collect(out, index, *, dispatch=False, expected=None):
    """Read sealed input only. The caller holds the campaign lock if dispatch is enabled."""
    batches = {}
    for cfg in m.stages(index["run"]):
        stage = cfg["stage"]
        folder = out / stage
        plan, book, papers = verified(folder, cfg, index["fingerprints"][stage])
        if dispatch and not (folder / "manifest.json").exists():
            with dispatch_lock(folder):
                rows_for(folder, plan, book, papers)
                issue(folder, plan, book, papers)
                plan, book, papers = verified(folder, cfg, index["fingerprints"][stage])
                rows = rows_for(folder, plan, book, papers)
                seal = check_seal(folder, plan, finish=True)
        else:
            seal = check_seal(folder, plan)
            rows = rows_for(folder, plan, book, papers)
        batches[stage] = plan, rows, seal["root"]
        if dispatch:
            print(stage, "record root:", seal["root"], flush=True)
            if stage == ("tools" if index["run"]["tools"] else "check"):
                diagnose(out, batches)
    roots = {stage: data[2] for stage, data in batches.items()}
    root = verify_root(out, index, roots, expected, finish=dispatch)
    print("Campaign root:", root, flush=True)
    return batches


def report(out, batches):
    write_csv(out / "check" / "summary.csv", batches["check"][1])
    diagnose(out, batches)
    comparison = {k: v for k, v in batches.items() if k != "check"}
    for stage, data in comparison.items():
        deliver(out / stage, *data)
    if comparison:
        summarize(out, batches)
    else:
        lines = ["# R29", "", "[能力预检](PREFLIGHT.md)", "", *usage(out, batches)]
        (out / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("Report:", out / "REPORT.md")
    return int(any(r["status"] != "ok" or (r["arm"] == "P" and not r["complete"])
                   for _, rows, _ in batches.values() for r in rows))


def pack(out, batches):
    """Archive only the verified replay inputs. Offline scoring regenerates all reports."""
    target = out.with_name(out.name + ".zip")
    fd = os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(fd, "wb") as stream, ZipFile(stream, "w", ZIP_DEFLATED) as archive:
        for name in ("campaign.json", "manifest.json"):
            archive.write(out / name, name)
        for stage, (plan, _, root) in batches.items():
            folder = out / stage
            seal = check_seal(folder, plan, root)
            for name in FOLDERS:
                archive.write(folder / name, f"{stage}/{name}/")
            for name in [*seal["files"], "manifest.json"]:
                archive.write(folder / name, f"{stage}/{name}")
    print("Private archive:", target)
