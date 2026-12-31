"""Build R32-Mac.zip from one Git commit, including its launcher and instructions."""
import argparse
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

ROOT = Path(__file__).resolve().parents[3]
R32 = "evals/development-upgrade/r32"
ACTIONS = ("resume", "score", "smoke")
# Retain historical readers and fixtures such as r21/results/guides, but omit past answer records.
PATHS = ("LICENSE", "clean-code/skills", "development-delivery/skills", "development-team/skills",
         *(f"evals/development-upgrade/r{i}" for i in range(20, 33)),
         ":(exclude,glob)**/r2?/history/**", ":(exclude,glob)**/r3[01]/history/**", ":(exclude,glob)**/results/*.*", ":(exclude,glob)**/private/**",
         ":(exclude,glob)**/*.jsonl", ":(exclude,glob)**/*.log", ":(exclude,glob)**/*.zip")


def snapshot(revision):
    commit = subprocess.check_output(["git", "rev-parse", "--verify", "--end-of-options",
                                      f"{revision}^{{commit}}"], cwd=ROOT, text=True).strip()
    if not re.fullmatch("[0-9a-f]{40}", commit):
        raise ValueError("无法确定完整的 Git 提交")
    data = subprocess.check_output(["git", "archive", "--format=zip", commit, "--", *PATHS], cwd=ROOT)
    return commit, data


def package_files(commit, data):
    with ZipFile(BytesIO(data)) as archive:
        if archive.comment != commit.encode("ascii") or f"{R32}/r32.py" not in archive.namelist():
            raise ValueError("提交与 R32 源码不匹配")
        if archive.testzip():
            raise ValueError("源码压缩包校验失败")
        launcher = archive.read(f"{R32}/mac/launch.py")
        script = archive.read(f"{R32}/mac/entry.command")
        readme = archive.read(f"{R32}/mac/README.md")
    revision = commit.encode("ascii")
    digest = sha256(data).hexdigest().encode("ascii")
    files = {"source.zip": data, "README.md": readme.replace(b"@REVISION@", revision),
             "launch.py": launcher.replace(b"@REVISION@", revision).replace(b"@SOURCE_SHA256@", digest)}
    for action in ACTIONS:
        files[f"{action}.command"] = script.replace(b"@ACTION@", action.encode("ascii"))
    files["SHA256SUMS"] = "".join(f"{sha256(content).hexdigest()}  {name}\n"
                                  for name, content in files.items()).encode("ascii")
    return files


def build(output, revision="HEAD"):
    commit, data = snapshot(revision)
    files = package_files(commit, data)
    with TemporaryDirectory(dir=output.parent) as folder:
        temp = Path(folder) / "bundle.zip"
        with ZipFile(temp, "w") as bundle:
            bundle.comment = commit.encode("ascii")
            for name, content in files.items():
                info = ZipInfo("R32-Mac/" + name)
                info.create_system = 3
                info.external_attr = (0o100755 if name.endswith(".command") else 0o100644) << 16
                info.compress_type = ZIP_STORED if name == "source.zip" else ZIP_DEFLATED
                bundle.writestr(info, content)
        with ZipFile(temp) as bundle:
            if bundle.testzip():
                raise ValueError("Mac 包校验失败")
        os.link(temp, output)  # Publish a complete file without replacing an existing package.
    return commit


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--revision", default="HEAD")
    args = parser.parse_args()
    try:
        print(build(args.output, args.revision), args.output)
    except (KeyError, OSError, ValueError, BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(1, f"打包失败，请核对提交、输出目录及是否已有同名文件。{error}\n")
