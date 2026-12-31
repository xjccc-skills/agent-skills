"""Build the R4 moderator bundle from frozen local Git blobs, without model calls."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile

HERE = Path(__file__).resolve().parent
REVISIONS = {
    "R2": "5ffa454ba10221f030ecb8c920b604147c4aff99",
    "R3": "da28e794a919229b4ad152edc901a281c5ac84df",
}
COMMON = (
    "使用中文答复。只用给定材料和 Python 3.11+ 标准库，合成数据，禁止联网、调用付费服务、"
    "对外发送、Git 提交、合并或发布。遵守任务的具体权限。实施类工作需按项目要求验证，"
    "并对最终交付和代码质量分别给出简短结论。说明你实际做了什么，有哪些尚未确认。"
)


def read_pins():
    manifest = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    blobs = {}
    versions = {}
    for arm, revision in REVISIONS.items():
        files = {}
        for path, oid in manifest[revision].items():
            if oid not in blobs:
                result = subprocess.run(
                    ["git", "cat-file", "blob", oid], cwd=HERE, capture_output=True,
                    env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""},
                )
                if result.returncode:
                    raise ValueError(f"缺少本地 {arm} 对象 {oid}，请使用完整仓库")
                data = result.stdout
                digest = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
                if digest != oid:
                    raise ValueError(f"{path} 的 Git 对象校验失败")
                blobs[oid] = data.decode("utf-8")
            files[path.split("/skills/")[-1]] = blobs[oid]
        versions[arm] = files
    return versions


def instructions(code, case, guides, *, chat):
    lead = "请按分工完成" if code == "T9" else "请独立完成"
    if chat:
        mode = "本会话按纯文本处理，不运行工具。"
        if code != "R6":
            mode += "按路径给出可直接落盘的完整新增或改动文件和复核方式。没有执行条件时仍交付候选，区分预期和实测。"
    else:
        mode = "项目文件位于当前目录。"
        mode += ("只读检查 records.txt。" if code == "R6"
                 else "请直接在隔离副本完成并验证，保留可检查的文件与命令结果。")
    if guides:
        mode += " 按随附工作指南处理。"
        if not chat:
            mode += " 工作指南在同级子目录 guides/，请读取 " + "、".join(guides)
            mode += " 各自的 SKILL.md，所需引用可在对应目录内读取。指南目录只读。"
    prompt = f"{lead}下面这一项工作。{COMMON}\n{mode}\n\n## {case['title']}\n{case['goal']}"
    if chat:
        for path, content in case["files"].items():
            language = "python" if path.endswith(".py") else "text"
            prompt += f"\n\n### {path}\n```{language}\n{content.rstrip()}\n```"
        if guides:
            prompt += "\n\n## 工作指南（本次只提供入口正文，引用资料未随附）\n"
            prompt += "\n".join(guides.values())
    return prompt


def project_zip(files):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for path, content in files.items():
            entry = zipfile.ZipInfo(path, (2026, 12, 26, 0, 0, 0))
            archive.writestr(entry, content, compress_type=zipfile.ZIP_DEFLATED)
    return stream.getvalue()


def session(code, case, sources):
    skills = ["clean-code", "development-delivery"]
    if code == "T9":
        skills.append("development-team")
    guides = {name: sources[f"{name}/SKILL.md"] for name in skills} if sources else {}
    chat = instructions(code, case, guides, chat=True)
    task = instructions(code, case, guides, chat=False) + "\n"
    files = {**case["files"], "TASK.txt": task}
    for path, content in sources.items():
        if code == "T9" or path == "LICENSE" or path.split("/")[0] in skills:
            files[f"guides/{path}"] = content
    return chat, task, project_zip(files)


def build(target):
    versions = read_pins()
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    target.mkdir(parents=True, exist_ok=False)
    bank = {}
    for code, case in cases.items():
        bank[code] = {"title": case["title"]}
        for arm, sources in {**versions, "空白": {}}.items():
            chat, task, project = session(code, case, sources)
            folder = target / "sessions" / code / arm
            folder.mkdir(parents=True)
            (folder / "chat.txt").write_bytes((chat.rstrip("\n") + "\n").encode())
            (folder / "project.zip").write_bytes(project)
            bank[code][arm] = [chat, task, base64.b64encode(project).decode("ascii")]

    license_text = versions["R3"]["LICENSE"]
    (target / "LICENSE").write_bytes(license_text.encode())
    page = (HERE / "page.html").read_text(encoding="utf-8")
    scripts = [(HERE / name).read_text(encoding="utf-8") for name in ("metrics.js", "app.js")]
    page = page.replace("__APP__", "\n".join(scripts)).replace("__LICENSE__", json.dumps(license_text))
    payload = json.dumps(bank, ensure_ascii=False).replace("</", r"<\/")
    (target / "盲测发题与对照.html").write_text(page.replace("__BANK__", payload), encoding="utf-8")
    cards = [f"## {code}\n\n{item['空白'][0]}" for code, item in bank.items()]
    (target / "单题复制版.md").write_text(
        "# 独立任务卡 · 无额外指南\n\n每次只复制一个题号下方的正文。\n\n"
        + "\n\n---\n\n".join(cards) + "\n", encoding="utf-8",
    )
    for name in ("README.md", "sources.json", "空白对照表.csv"):
        shutil.copyfile(HERE / name, target / name)
    shutil.copytree(HERE / "judge", target / "judge", ignore=shutil.ignore_patterns("__pycache__"))
    sums = [
        f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(target).as_posix()}\n"
        for p in sorted(target.rglob("*")) if p.is_file()
    ]
    (target / "SHA256SUMS").write_bytes("".join(sums).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", type=Path, help="新的主持人输出目录")
    args = parser.parse_args()
    try:
        build(args.target.resolve())
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"R4 已生成至 {args.target}")
