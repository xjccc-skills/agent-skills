"""Replay the three D7 batches locally. Only the existing browser scorer is used."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

import bench
from trial import D7_SUITES, ROOT, SCORER
from visual_review import _path, _read_object, _scores, _verified


@dataclass(frozen=True)
class Original:
    states: dict[str, tuple[str, str]]
    coverage: str
    images: dict[str, str]
    checked_images: bool
    summary_hash: str


def _states(rows):
    return {r["id"]: (r["status"], r["dispatch"]) for r in rows}


def _inspect(source, suite, target, expected):
    plan = _read_object(source, "plan.json")
    if plan.get("suite") != suite or plan.get("scorer") != "D7.1":
        raise ValueError(f"请按顺序提供 {suite} 的 D7.1 原始生成目录")
    for name in ("scores.csv", "summary.json", "visual-evidence.json", "dispatch.json"):
        if not (source / name).is_file():
            raise ValueError(f"{suite} 缺少 {name}，逐卷比较需要保留原批次")
    bench.recheck_batch(source, target, dry_run=True, expect_coverage=expected)
    rows = list(_scores(source))
    states = _states(rows)
    if not set(states.values()) <= {("rated", "answered"), ("missing", "error")}:
        raise ValueError(f"{suite} 含未完成或格式无效的答卷，请用 bench.py recheck 单独复查")
    coverage = f"{sum(status == 'rated' for status, _ in states.values())}/{len(states)}"
    if expected and coverage != expected:
        raise ValueError(f"{suite} 原评分覆盖 {coverage}，与预期 {expected} 不符")
    images = _read_object(source, "visual-evidence.json").get("records")
    if (not isinstance(images, dict) or images.keys() != states.keys()
            or not all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v) for v in images.values())):
        raise ValueError(f"{suite} 图版清单编号或摘要无效")
    checked = _path(source, "shots").exists()
    if checked:
        _verified(source, rows, plan=plan)
    else:
        print(f"{suite} 未保留原图，仅与原图版清单比较")
    return Original(states, coverage, images, checked, bench.digest((source / "summary.json").read_bytes()))


def _replay(source, target, jobs, original):
    code = bench.recheck_batch(source, target, jobs=jobs, expect_coverage=original.coverage)
    # Partial runs return 1. Reject even a different missing ID at the same count.
    errors = sorted(key for key, (_, dispatch) in original.states.items() if dispatch == "error")
    if _states(_scores(target)) != original.states or code != int(bool(errors)):
        raise ValueError(f"{target.name} 复算状态与原记录不一致，请检查本地报告。没有打包")
    after = _read_object(target, "visual-evidence.json")["records"]
    if after.keys() != original.images.keys():
        raise ValueError(f"{target.name} 图版编号与原批次不符")
    changed = sorted(key for key, digest in original.images.items() if digest != after[key])
    if original.summary_hash != bench.digest((source / "summary.json").read_bytes()):
        raise ValueError(f"{target.name} 复算期间原成绩有变化")
    return dict(coverage=original.coverage, original_errors=errors, changed_images=changed,
                original_images_checked=original.checked_images, original_summary_sha256=original.summary_hash)


def _pack(out, batches):
    inventory = dict(source_scorer="D7.1", scorer=SCORER, batches=batches, files={})
    archive = out / "D7.1-Results.zip"
    with TemporaryDirectory(dir=out) as folder:
        pending = Path(folder) / archive.name
        with ZipFile(pending, "x", ZIP_DEFLATED) as bundle:
            for suite in D7_SUITES:
                for name in ("changes.csv", "scores.csv", "summary.json"):
                    path = f"{suite}/{name}"
                    data = (out / path).read_bytes()
                    inventory["files"][path] = bench.digest(data)
                    bundle.writestr(path, data)
            bundle.writestr("inventory.json", json.dumps(inventory, ensure_ascii=False, indent=2))
        pending.rename(archive)
    print(f"三批复核完成，生成与评审请求均为 0 · {archive}")


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("sources", nargs=3, type=Path, metavar="BATCH", help="D7, D7-check, D7-review")
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument("--expect-coverage", nargs=3, metavar="RATED/PLANNED")
    cli.add_argument("--jobs", type=int, default=1)
    cli.add_argument("--dry-run", action="store_true", help="check all inputs without opening a browser")
    args = cli.parse_args(argv)
    sources = [p.expanduser().resolve() for p in args.sources]
    out = args.out.expanduser().resolve()
    if args.jobs < 1 or out.exists() or out.is_relative_to(ROOT) or any(out.is_relative_to(p) for p in sources):
        raise ValueError("请使用仓库和三批原卷以外的新目录，并发数至少为 1")
    expected = args.expect_coverage or [None] * len(D7_SUITES)
    batches = list(zip(D7_SUITES, sources, strict=True))
    checks = {s: _inspect(p, s, out / s, n) for (s, p), n in zip(batches, expected, strict=True)}
    if args.dry_run:
        return 0
    out.mkdir(mode=0o700, parents=True)
    results = {s: _replay(p, out / s, args.jobs, checks[s]) for s, p in batches}
    _pack(out, results)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyError, OSError, RuntimeError, ValueError) as exc:
        sys.exit(f"离线复核停止 · {exc}")
