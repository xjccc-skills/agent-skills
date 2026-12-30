"""Verify the fixed evaluator on each launch and keep state inside this unpacked folder."""
import argparse
from fnmatch import fnmatchcase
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


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("action", choices=("run", "score", "smoke"))
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        raise SystemExit("需要 Python 3.11 或更新版本，推荐 Python 3.12。")
    if args.action != "smoke" and any(
            fnmatchcase(entry.name.casefold(), pattern)
            for entry in HERE.iterdir()
            for pattern in ("r3[1-5]-issued*.json", "r3[1-5]-analysis.zip")):
        raise SystemExit("检测到往轮记录。请单独解压 R36-Mac，保留原测试目录。")
    data = (HERE / "source.zip").read_bytes()
    if sha256(data).hexdigest() != SOURCE:
        raise SystemExit("源码摘要不匹配。请保留现有目录和进度，核对原始压缩包。")
    with TemporaryDirectory(prefix="r36-") as tmp:
        with ZipFile(BytesIO(data)) as archive:
            if archive.comment != REVISION.encode("ascii"):
                raise SystemExit("源码与固定版本不符，已停止。")
            archive.extractall(tmp)
        entry = Path(tmp) / "evals/development-upgrade/r36/r36.py"
        cmd = [sys.executable, "-E", "-s", "-B", str(entry), args.action, "--revision", REVISION]
        return subprocess.run(cmd, cwd=HERE).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, BadZipFile) as exc:
        sys.exit(f"无法启动（{type(exc).__name__}）。请检查源码包及文件夹权限。")
