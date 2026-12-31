"""Verify the code archive and locate the previously used R31 folder."""
import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

HERE = Path(__file__).resolve().parent
REVISION = "@REVISION@"
SOURCE = "@SOURCE_SHA256@"


def locate(explicit):
    if explicit:
        return explicit.expanduser().resolve()
    sibling = HERE.parent / "R31-Mac"
    if (sibling / "private/round-0001/root.json").is_file():
        return sibling.resolve()
    if sys.platform == "darwin":
        prompt = 'POSIX path of (choose folder with prompt "请选择上次实际运行的 R31-Mac 文件夹，里面有 private 目录")'
        selected = subprocess.run(["/usr/bin/osascript", "-e", prompt], text=True, capture_output=True)
        if selected.returncode or not selected.stdout.strip():
            raise SystemExit("未选目录，已取消。")
        return Path(selected.stdout.rstrip("\n")).resolve()
    raise SystemExit("请在命令后附上原 R31-Mac 文件夹路径。")


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("action", choices=("resume", "score", "smoke"))
    parser.add_argument("folder", type=Path, nargs="?")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        raise SystemExit("请使用 Python 3.11 或更高版本。")
    data = (HERE / "source.zip").read_bytes()
    if sha256(data).hexdigest() != SOURCE:
        raise SystemExit("源码摘要不匹配，请重新解压原包。")
    with TemporaryDirectory(prefix="r32-") as tmp:
        with ZipFile(BytesIO(data)) as archive:
            if archive.comment != REVISION.encode():
                raise SystemExit("源码与提交版本不符。")
            archive.extractall(tmp)
        entry = Path(tmp) / "evals/development-upgrade/r32/r32.py"
        cmd = [sys.executable, "-E", "-s", "-B", str(entry), args.action, "--revision", REVISION]
        if args.action != "smoke":
            cmd.extend(["--r31", str(locate(args.folder))])
        return subprocess.run(cmd, cwd=HERE).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, BadZipFile) as exc:
        sys.exit(f"无法启动（{type(exc).__name__}），请检查源码包及目录权限。")
