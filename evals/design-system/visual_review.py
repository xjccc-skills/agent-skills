"""Collect visual ratings blind, then pair only complete, unchanged screenshot sets."""
import csv
import hashlib
from html import escape
import io
import json
from pathlib import Path
import re
import sys
import tempfile
from zipfile import ZipFile, ZipInfo

from compare_report import CASES, HEAD, RUBRIC, blind_page, screenshots
from model_hosts import validate_model
from trial import ARMS

DIMENSIONS = ("层次", "排版", "留白", "配色", "一致性")
FIELDS = ("id", "case", "图版", *DIMENSIONS, "依据")


def _path(out, name):
    path = out / name
    if path.resolve() != out.resolve() / name:
        raise ValueError("视觉评审文件不可使用符号链接")
    return path


def _read(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file, strict=True)
        try:
            names = reader.fieldnames or []
            if (len(names) != len(set(names)) or not set(fields).issubset(names)
                    or (fields == FIELDS and names != list(FIELDS))):
                raise ValueError(f"{path.name} 表头不匹配")
            for row in reader:
                if None in row or None in row.values():
                    raise ValueError(f"{path.name} 第 {reader.line_num} 行列数错误")
                yield row
        except csv.Error as error:
            raise ValueError(f"{path.name} 不是完整的 CSV") from error


def _scores(out):
    fields = ("id", "case", "model", "repeat", "arm", "status", "narrow", "wide")
    for row in _read(_path(out, "scores.csv"), fields):
        if not re.fullmatch("[1-9][0-9]*", row["repeat"]):
            raise ValueError("轮次无效")
        row["repeat"] = int(row["repeat"])
        row["screenshots"] = [row["narrow"], row["wide"]] if row["narrow"] or row["wide"] else []
        yield row


def _images(key):
    return [f"shots/{key}-{size}.png" for size in ("narrow", "wide")]


def _snapshot(out, rows):
    evidence, eligible, groups = {}, {}, {}
    for row in rows:
        key, case, arm = row["id"], row["case"], row["arm"]
        status, model, repeat = row["status"], validate_model(row["model"]), row["repeat"]
        if not re.fullmatch("[0-9a-f]{16}", key) or key in evidence:
            raise ValueError("匿名编号无效或重复")
        if case not in CASES or type(repeat) is not int or repeat < 1 or status not in ("rated", "missing", "invalid"):
            raise ValueError(f"{key} 题目、轮次或状态无效")
        group = groups.setdefault(model, {}).setdefault((case, repeat), {})
        if arm not in set(ARMS) or arm in group:
            raise ValueError(f"{key} 组别无效或重复")
        group[arm] = key
        paths = _images(key) if status == "rated" else []
        if row["screenshots"] != paths:
            raise ValueError(f"{key} 截图路径或数量不符")
        # Bind every ID to its original assignment and both image contents, independent of CSV order.
        digest = hashlib.sha256(json.dumps([key, model, case, repeat, arm, status]).encode())
        images = hashlib.sha256()
        for name in paths:
            path = _path(out, name)
            if not path.is_file() or not path.stat().st_size:
                raise ValueError(f"{key} 缺少截图证据")
            with path.open("rb") as image:
                images.update(hashlib.file_digest(image, "sha256").digest())
        digest.update(images.digest())
        evidence[key] = digest.hexdigest()
        if paths:
            eligible[key] = (case, "img-" + images.hexdigest()[:20])
    if not groups or any(group.keys() != set(ARMS) for tasks in groups.values() for group in tasks.values()):
        raise ValueError("每题每轮必须保留三组记录")
    return evidence, eligible, groups


def _has_marks(sheet):
    return any(row[name] for row in _read(sheet, FIELDS) for name in FIELDS[3:])


def check_rerender(out: Path) -> None:
    """Do not replace PNGs under a published review, even if the CSV was moved."""
    sheet = _path(out, "visual.csv")
    if (any(_path(out, name).exists() for name in ("visual-report.html", "visual-summary.json"))
            or (sheet.exists() and _has_marks(sheet))):
        raise ValueError("已存在视觉评分或报告。请保留原目录，在副本中移出 visual* 文件后复算")


def prepare(out: Path, rows: list[dict]) -> None:
    """Refresh an empty template on resume. Never attach existing marks to new images."""
    evidence, eligible, _ = _snapshot(out, rows)
    sheet = _path(out, "visual.csv")
    manifest = _path(out, "visual-evidence.json")
    if sheet.exists():
        if manifest.exists() and json.loads(manifest.read_bytes()) == evidence:
            return
        if _has_marks(sheet):
            print("视觉评审证据已变化，保留旧评分。请备份移走 visual.csv 和 visual-evidence.json，"
                  "重新执行 score 后再盲评。", file=sys.stderr)
            return
    with sheet.open("w", encoding="utf-8", newline="") as file:
        _template(file, eligible)
    manifest.write_text(json.dumps(evidence, sort_keys=True) + "\n", encoding="utf-8")


def _template(file, eligible):
    writer = csv.writer(file)
    writer.writerow(FIELDS)
    for key in sorted(eligible, key=lambda k: (eligible[k][0], k)):
        writer.writerow([key, *eligible[key]] + [""] * (len(FIELDS) - 3))


def _verified(out, rows=None):
    evidence, eligible, groups = _snapshot(out, _scores(out) if rows is None else rows)
    if json.loads(_path(out, "visual-evidence.json").read_bytes()) != evidence:
        raise ValueError("截图或分组已变化，请重新盲评")
    return evidence, eligible, groups


def pack(out: Path) -> None:
    """Bundle only the intended reports and their PNGs. Never include answers or existing reviews."""
    _, eligible, _ = _verified(out)
    if not eligible:
        raise ValueError("没有可供评审的双视口截图")
    blank = io.StringIO(newline="")
    _template(blank, eligible)
    gallery = blind_page([{"id": key, "case": fields[0], "screenshots": _images(key)}
                          for key, fields in eligible.items()])
    files = {"blind": (), "results": ("report.html", "scores.csv", "summary.json")}
    for kind, names in files.items():
        archive = _path(out, kind + ".zip")
        with tempfile.NamedTemporaryFile(dir=out, delete=False) as temp:
            pending = Path(temp.name)
        try:
            with ZipFile(pending, "w") as bundle:
                # Sorted opaque IDs and fixed timestamps keep the dispatch order private.
                for name in names:
                    bundle.writestr(ZipInfo(name), _path(out, name).read_bytes())
                if kind == "blind":
                    bundle.writestr(ZipInfo("blind.html"), gallery.encode())
                    bundle.writestr(ZipInfo("visual.csv"), blank.getvalue().encode())
                for key in sorted(eligible):
                    for name in _images(key):
                        bundle.writestr(ZipInfo(name), _path(out, name).read_bytes())
            pending.replace(archive)
        finally:
            pending.unlink(missing_ok=True)


def _ratings(out, eligible):
    seen, ratings = set(), {}
    for row in _read(_path(out, "visual.csv"), FIELDS):
        key = row["id"]
        if key in seen or key not in eligible or (row["case"], row["图版"]) != eligible[key]:
            raise ValueError("视觉评分编号重复、混卷或图版不符")
        seen.add(key)
        scores = [row[d].strip() for d in DIMENSIONS]
        note = row["依据"].strip()
        if not any(scores) and not note:
            continue
        if not note or any(v not in ("0", "1", "2") for v in scores):
            raise ValueError(f"{key} 须填写五项整数分和可见依据，或留空这六栏")
        ratings[key] = (list(map(int, scores)), note)
    if seen != eligible.keys():
        raise ValueError("视觉评分表有缺行，未评请保留编号和题目")
    return ratings


def _paired(group, ratings):
    return all(key in ratings for key in group.values())


def _summary(groups, ratings):
    paired = [group for group in groups.values() if _paired(group, ratings)]
    count = len(paired)
    arms = {}
    for arm in ARMS:
        marks = [ratings[group[arm]][0] for group in paired]
        total = sum(map(sum, marks)) if count else None
        means = {d: sum(row[i] for row in marks) / count if count else None for i, d in enumerate(DIMENSIONS)}
        arms[arm] = dict(points=total, mean_points=total / count if count else None, mean_dimensions=means)
    return dict(planned=len(groups), paired=count, arms=arms)


def _table(stats):
    table = ['<table><thead><tr><th scope="col">视觉指标</th>']
    table.extend(f'<th scope="col">{arm} 组</th>' for arm in ARMS)
    table.append("</tr></thead><tbody>")
    rows = [{"均分 / 10": a["mean_points"], **a["mean_dimensions"]} for a in stats["arms"].values()]
    for label in rows[0]:
        table.append(f'<tr><th scope="row">{label}</th>')
        table.extend("<td>—</td>" if row[label] is None else f"<td>{row[label]:.2f}</td>" for row in rows)
        table.append("</tr>")
    return "".join(table) + "</tbody></table>"


def reveal(out: Path) -> dict:
    """Produce a separate report. Ignore all automatic point values."""
    _, eligible, models = _verified(out)
    ratings = _ratings(out, eligible)
    result = {"models": {}}
    page = [HEAD, "<main><h1>视觉盲评</h1>", f"<p>{escape(RUBRIC)}</p>",
            "<p>各维度均分满分 2 分。仅汇总同型号、同题、同轮三份均有评分的组合，单独展示视觉分。</p>"]
    for model, groups in sorted(models.items()):
        stats = _summary(groups, ratings)
        result["models"][model] = stats
        page.append(f'<h2>{escape(model)} · 完整配对 {stats["paired"]} / {stats["planned"]}</h2>')
        page.append(_table(stats))
        for (case, repeat), group in sorted(groups.items()):
            title = f"{CASES[case]} · 第 {repeat} 轮"
            if not _paired(group, ratings):
                gaps = [f'{arm} 组{"未评" if key in eligible else "无可评截图"}'
                        for arm, key in sorted(group.items()) if key not in ratings]
                page.append(f"<p>{title} · {'、'.join(gaps)}，整组排除</p>")
                continue
            page.append(f'<details><summary>{title}</summary><div class="samples">')
            for arm in ARMS:
                key = group[arm]
                scores, note = ratings[key]
                images = screenshots({"id": key, "screenshots": _images(key)})
                page.append(f'<article><div><h3>{arm} 组 · {sum(scores)} 分</h3><code>{key}</code>'
                            f'<p>{escape(note)}</p></div>{images}</article>')
            page.append("</div></details>")
    page.append("</main></body></html>")
    report = _path(out, "visual-report.html")
    summary = _path(out, "visual-summary.json")
    summary.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report.write_text("".join(page) + "\n", encoding="utf-8")
    return result
