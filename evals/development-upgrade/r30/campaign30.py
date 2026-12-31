"""Run isolated comparisons, resume unissued work and archive sealed inputs."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

import materials30 as m
from adapter30 import Unavailable
from campaign29 import FOLDERS, queue, verify_root
from guard30 import issue, pending
from paper import ROOT, digest, encode, save
from records23 import check_seal, dispatch_lock, load
from scoring30 import replay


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
    index = dict(version=30, run=run, fingerprints=fingerprints)
    save(out / "campaign.json", index)
    return index


def verified(folder, cfg, fingerprint):
    plan, book, papers = m.build(cfg)
    if (folder.is_symlink() or any((folder / name).is_symlink() for name in FOLDERS)
            or plan["fingerprint"] != fingerprint or encode(load(folder / "plan.json")) != encode(plan)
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
    if index["version"] != 30 or set(index["fingerprints"]) != {c["stage"] for c in m.stages(run)}:
        raise ValueError("unexpected campaign stages")
    return index


def progress(out):
    index = index_for(out)
    roots = {}
    for cfg in m.stages(index["run"]):
        stage = cfg["stage"]
        folder = out / stage
        data = verified(folder, cfg, index["fingerprints"][stage])
        if (folder / "manifest.json").exists():
            roots[stage] = check_seal(folder, data[0])["root"]
        rows = replay(folder, *data)
        for model in cfg["models"]:
            group = [r for r in rows if r["model"] == model]
            print(stage, model, "sealed" if stage in roots else "open",
                  *(f"{k}={sum(r[k] for r in group)}" for k in
                    ("unissued", "retry_unissued", "first_unknown", "retry_unknown", "first_sent", "retry_sent")))
    if (out / "manifest.json").exists():
        verify_root(out, index, roots)


def collect(out, index, *, dispatch=False, expected=None):
    """Read sealed input only. The caller holds the campaign lock if dispatch is enabled."""
    batches = {}
    unavailable = set()
    for cfg in m.stages(index["run"]):
        stage = cfg["stage"]
        folder = out / stage
        plan, book, papers = verified(folder, cfg, index["fingerprints"][stage])
        if dispatch and not (folder / "manifest.json").exists():
            with dispatch_lock(folder):
                previous = replay(folder, plan, book, papers)
                issue(folder, plan, book, papers, previous, unavailable)
                plan, book, papers = verified(folder, cfg, index["fingerprints"][stage])
                rows = replay(folder, plan, book, papers)
                if any(pending(row) for row in rows):
                    if not unavailable:
                        raise ValueError("unissued work remains")
                    continue
                seal = check_seal(folder, plan, finish=True)
        else:
            seal = check_seal(folder, plan)
            rows = replay(folder, plan, book, papers)
        batches[stage] = plan, rows, seal["root"]
        if dispatch:
            print(stage, "record root:", seal["root"], flush=True)
    if unavailable:
        raise Unavailable("unavailable models, resume after recovery: " + ", ".join(sorted(unavailable)))
    if dispatch and encode(index) != encode(index_for(out)):
        raise ValueError("campaign changed during dispatch")
    roots = {stage: data[2] for stage, data in batches.items()}
    root = verify_root(out, index, roots, expected, finish=dispatch)
    print("Campaign root:", root, flush=True)
    return batches


def archive_entries(out, batches):
    """Bind every member to the same checked input as offline scoring."""
    index = index_for(out)
    roots = {stage: data[2] for stage, data in batches.items()}
    verify_root(out, index, roots)
    entries = {name: digest((out / name).read_bytes()) for name in ("campaign.json", "manifest.json")}
    for stage, (plan, _, root) in batches.items():
        folder = out / stage
        seal = check_seal(folder, plan, root)
        entries.update({f"{stage}/{name}/": digest(b"") for name in FOLDERS})
        entries.update({f"{stage}/{name}": value for name, value in seal["files"].items()})
        entries[f"{stage}/manifest.json"] = digest((folder / "manifest.json").read_bytes())
    return entries


def pack(out, batches):
    """Only publish a complete archive. Concurrent packers cannot overwrite one another."""
    target = out.with_name(out.name + ".zip")
    entries = archive_entries(out, batches)
    with TemporaryDirectory(dir=out.parent) as private:
        temp = Path(private) / "archive.part"
        temp.touch(mode=0o600, exist_ok=False)
        with ZipFile(temp, "w", ZIP_DEFLATED) as archive:
            for name in entries:
                archive.write(out / name, name)
        with ZipFile(temp) as archive:
            if (archive.namelist() != list(entries)
                    or any(digest(archive.read(name)) != checksum for name, checksum in entries.items())):
                raise ValueError("private archive verification failed")
        os.link(temp, target)
    print("Private archive:", target)
