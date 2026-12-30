"""Verify the pinned evaluator before each operation. All durable state stays beside this launcher."""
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
SOURCE_SHA256 = "@SOURCE_SHA256@"


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("action", choices=("run", "score", "repair", "smoke"))
    parser.add_argument("--model")
    args = parser.parse_args()
    if args.model is not None and args.action not in ("run", "repair"):
        parser.error("离线操作不接受 --model")
    if sys.version_info < (3, 11):
        raise SystemExit("需要 Python 3.11 或更新版本，推荐 Python 3.12。")
    data = (HERE / "source.zip").read_bytes()
    if sha256(data).hexdigest() != SOURCE_SHA256:
        raise SystemExit("源码 SHA-256 不符，请重新解压原始包。")
    with TemporaryDirectory(prefix="r31-") as tmp:
        with ZipFile(BytesIO(data)) as source:
            if source.comment != REVISION.encode("ascii"):
                raise SystemExit("源码 Git 提交不符，请重新解压原始包。")
            source.extractall(tmp)
        entry = Path(tmp) / "evals/development-upgrade/r31/r31.py"
        command = [sys.executable, "-B", str(entry), args.action, "--revision", REVISION]
        if args.model is not None:
            command.extend(["--model", args.model])
        return subprocess.run(command, cwd=HERE).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, BadZipFile) as error:
        sys.exit(f"启动失败（{type(error).__name__}），请检查源码包与目录权限。")
