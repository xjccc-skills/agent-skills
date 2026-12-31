"""Replay a sealed R25 directory or private ZIP. Never issue a request or edit the source."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
from zlib import error as CompressionError

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BASE_HASH = "93f4e50ef0276596ee79fc6ef1800dcb3d2b2a365aaee151f7de48041715d68f"
FOLDERS = {"answers", "issued", "receipts", "papers"}
FILES = {"plan.json", "manifest.json", "queue.csv", ".dispatch.lock", "REPORT.md",
         "summary.csv", "totals.csv", "breakdown.csv", "comparison.csv"}
TRIAL_FILE = re.compile(r"(?:papers/[0-9a-f]{20}\.md|issued/[0-9a-f]{20}|"
                        r"answers/[0-9a-f]{20}\.json|receipts/[0-9a-f]{20}\.(first|retry)\.json)")
PARTIAL_RECEIPT = re.compile(r"receipts/[0-9a-f]{20}\.(first|retry)\.part")
MAX_FILE = 32 << 20
MAX_TOTAL = 512 << 20
MAX_ENTRIES = 65536


def trusted_tree(root):
    """Only the checked-out evaluators supply executable modules and frozen guide paths."""
    for n in range(20, 27):
        folder = HERE.parent / f"r{n}"
        for pattern in ("*.py", "cases/*.md", "baseline/*.md", "baseline/manifest.json"):
            for source in folder.glob(pattern):
                if source.name.startswith("test_"):
                    continue
                target = root / source.relative_to(ROOT)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
    baseline = HERE / "baseline"
    manifest = (baseline / "manifest.json").read_bytes()
    if sha256(manifest).hexdigest() != BASE_HASH:
        raise ValueError("changed R25 guide manifest")
    for name, entry in json.loads(manifest)["files"].items():
        data = (baseline / name).read_bytes()
        if sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError("changed R25 guide")
        target = root / entry["source"]
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return root / HERE.relative_to(ROOT)


def stage_batch(source, target):
    """Copy only R25 data into a separate tree, even for an unpacked batch."""
    for folder in FOLDERS:
        (target / folder).mkdir(parents=True)
    seen, total = set(), 0

    def accept(name, directory, size, *, unpublished=False):
        nonlocal total
        if name in seen or len(seen) >= MAX_ENTRIES:
            raise ValueError("duplicate or excessive batch entries")
        seen.add(name)
        if directory:
            if name not in FOLDERS:
                raise ValueError("unexpected directory")
        elif not unpublished and name not in FILES and not TRIAL_FILE.fullmatch(name):
            raise ValueError("unexpected batch file")
        total += size
        if size > MAX_FILE or total > MAX_TOTAL:
            raise ValueError("oversize batch")

    def copy(name, handle, size):
        with (target / name).open("xb") as dest:
            shutil.copyfileobj(handle, dest)
            if dest.tell() != size:
                raise ValueError("file size changed")

    if source.is_symlink():
        raise ValueError("linked batch")
    if source.is_dir():
        for path in source.glob("**/*"):
            info = path.lstat()
            directory = stat.S_ISDIR(info.st_mode)
            if not directory and (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1):
                raise ValueError("linked or nonregular input")
            name = path.relative_to(source).as_posix()
            # R21 publish replaces the .json suffix. Interrupted writes were never sealed.
            partial = PARTIAL_RECEIPT.fullmatch(name) is not None
            accept(name, directory, info.st_size, unpublished=partial)
            if not directory and not partial:
                with path.open("rb") as stream:
                    copy(name, stream, info.st_size)
        if not FOLDERS <= seen:
            raise ValueError("incomplete directory")
        return
    if not source.is_file() or source.stat().st_size > MAX_TOTAL:
        raise ValueError("expected a sealed directory or bounded ZIP")
    with ZipFile(source) as archive:
        for entry in archive.infolist():
            directory = entry.is_dir()
            kind = stat.S_IFMT(entry.external_attr >> 16)
            if (entry.orig_filename != entry.filename or entry.flag_bits & 1
                    or kind not in (0, stat.S_IFDIR if directory else stat.S_IFREG)
                    or entry.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
                    or directory and entry.file_size):
                raise ValueError("unsupported ZIP entry")
            name = entry.filename.removesuffix("/")
            accept(name, directory, entry.file_size)
            if not directory:
                with archive.open(entry) as stream:
                    copy(name, stream, entry.file_size)


def compare(row, book, paper, reader):
    from grading26 import assess, review_errors
    from materials25 import PROBES
    from paper import decode, encode
    import trials25

    replies = {}

    def original_read(trial, phase, material):
        replies[phase] = reader.read(trial, phase, material)
        return replies[phase]

    old = trials25.trial(book, row, paper, original_read)
    task = row["task"]
    if reader.manual and old["status"] == "missing":
        raise ValueError("incomplete manual batch")
    grade = trials25.assess if task in PROBES else assess
    scores = {phase: grade(task, reply, book, reads)[0] for phase, (reply, reads) in replies.items()}
    last = "retry" if "retry" in replies else "first"
    first, final = scores["first"], scores[last]
    review = "review" in task and final.status == "ok"
    misses, extras = review_errors(task, decode(replies[last][0].raw)["answer"]) if review else (None, None)
    keys = ("id", "model", "task", "repeat", "arm", "mode", "first_sent", "retry",
            "first_tokens", "retry_tokens", "tokens")
    return dict({key: old[key] for key in keys},
                r25_first=old["first"], r26_first=int(first.complete),
                r25_complete=old["complete"], r26_complete=int(final.complete),
                r25_first_status=old["first_status"], r26_first_status=first.status,
                r25_status=old["status"], r26_status=final.status,
                r25_first_failures=old["first_failures"], r26_first_failures=encode(first.failed("")),
                r25_last_failures=old["last_failures"], r26_last_failures=encode(final.failed("")),
                r25_review_misses=old["review_misses"] if review else None,
                r25_false_positives=old["false_positives"] if review else None,
                r26_review_misses=misses, r26_false_positives=extras)


def report(rows, cfg, root, pinned):
    def count(key):
        return sum(r[key] for r in rows if r[key] is not None)

    n, sent = len(rows), count("first_sent")
    retry = f'{count("retry")}/{sent}' if cfg["retry"] and sent else "不适用"
    reviews = sum(r["r26_review_misses"] is not None for r in rows)
    text = [
        "# R25 原答离线复评", "", f"记录根 `{root}`",
        "已匹配外部指定的记录根。" if pinned else "已校验包内清单，未提供独立保存的记录根。", "",
        "按 R25 重建试卷、读页与返工顺序，复用原始作答。未向模型发出请求。"
        "首答和末答以全部排卷为分母，缺卷保留。末答沿用原返工，不推断新规则下模型会如何重答。",
        "", f"已发首答 {sent}/{n}，实际返工 {retry}。Token 来自原回执，缺测留空。",
        "", "| 规则 | 首答通过 | 末答通过 | 末答审查漏报 | 末答审查误报 |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for version in ("r25", "r26"):
        misses = count(version + "_review_misses") if reviews else "—"
        extras = count(version + "_false_positives") if reviews else "—"
        text.append(f'| {version.upper()} | {count(version + "_first")}/{n} | '
                    f'{count(version + "_complete")}/{n} | {misses} | {extras} |')
    text.extend(["", f"可判定的末答审查卷共 {reviews} 份。R25 沿用历史检查标签，R26 按样本分别统计漏报和误报，"
                 "两行错误数口径不同。逐卷结果见 comparison.csv。"])
    if cfg["study"] == "probe":
        text.extend(["", "本批为原工具预检，两行均沿用 R25 题面、校验码和判定规则。"])
    return "\n".join(text) + "\n"


def evaluate(expected):
    """Run in an isolated interpreter with only the trusted code tree on the import path."""
    import bootstrap26
    import materials25
    import records23
    from trials24 import Replay

    batch = Path("batch").resolve()
    plan, book, papers = materials25.verify(batch)
    sealed = records23.check_seal(batch, plan, expected)
    if {p.stem for p in (batch / "papers").iterdir()} != set(papers):
        raise ValueError("unexpected paper")
    reader = Replay(batch, plan, book)
    rows = [compare(row, book, papers[row["id"]], reader) for row in plan["trials"]]
    reader.done()
    with Path("comparison.csv").open("x", encoding="utf-8", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    summary = report(rows, plan["config"], sealed["root"], expected is not None)
    Path("REPORT.md").write_text(summary, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expect-root")
    args = parser.parse_args()
    out = args.out.resolve()
    if (out.exists() or args.out.is_symlink() or out.is_relative_to(ROOT)
            or out.is_relative_to(args.source.resolve())):
        parser.error("choose a new directory outside the repository and the source batch")
    if args.expect_root is not None and not re.fullmatch("[0-9a-f]{64}", args.expect_root):
        parser.error("invalid record root")
    try:
        with TemporaryDirectory() as temp:
            work = Path(temp)
            stage_batch(args.source, work / "batch")
            code = trusted_tree(work / "code")
            worker = ("import sys; sys.path.insert(0, sys.argv[1]); "
                      "from regrade25 import evaluate; evaluate(sys.argv[2] or None)")
            result = subprocess.run([sys.executable, "-I", "-B", "-c", worker, str(code),
                                     args.expect_root or ""], cwd=work, capture_output=True, text=True)
            if result.returncode:
                reason = result.stderr.splitlines()[-1] if result.stderr else "incomplete replay"
                raise ValueError(reason)
            out.mkdir(parents=True)
            for name in ("REPORT.md", "comparison.csv"):
                shutil.copyfile(work / name, out / name)
    except (BadZipFile, CompressionError, EOFError, OSError, ValueError, NotImplementedError) as exc:
        parser.error(str(exc))
    print(out / "REPORT.md")


if __name__ == "__main__":
    main()
