"""Exercise only the bundled synthetic starters and frozen examples."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent


def check(folder, args, expected_error=None):
    res = subprocess.run([sys.executable, "-B", *args], cwd=folder,
                         text=True, capture_output=True, timeout=20)
    log = res.stdout + res.stderr
    if expected_error is None:
        valid = res.returncode == 0
    else:
        valid = res.returncode == 1 and expected_error in log
    if not valid:
        raise RuntimeError(f"{args}\n{log}")


def run(key, version, work):
    with zipfile.ZipFile(HERE.parent / "sessions" / key / "空白/project.zip") as archive:
        archive.extractall(work)
    if version == "mutant":
        shutil.copyfile(HERE / key / "reference/test_fix.py", work / "test_fix.py")
    if version != "starter":
        shutil.copytree(HERE / key / version, work, dirs_exist_ok=True)
    shutil.copyfile(HERE / key / "probe.py", work / "probe.py")
    broken = version in ("starter", "mutant")
    check(work, ["-m", "unittest", "-v"], "AssertionError" if version == "mutant" else None)
    check(work, ["-m", "unittest", "-v", "probe"],
          "AssertionError" if broken and key != "K2" else None)
    if key == "M7":
        check(work, ["policy/check.py"], "negative trays accepted" if broken else None)
    if key == "Q4" and sys.platform.startswith("linux"):
        shutil.copyfile(HERE / key / "write_fault.py", work / "write_fault.py")
        check(work, ["write_fault.py"], "AssertionError" if broken else None)


if __name__ == "__main__":
    for key in ("K2", "M7", "Q4", "T9"):
        versions = ["starter", "reference"]
        if key == "Q4":
            versions.append("mutant")
        if key == "T9":
            versions.append("alternative")
        for version in versions:
            with tempfile.TemporaryDirectory() as tmp:
                run(key, version, Path(tmp))
                print(key, version, "as expected")
    if not sys.platform.startswith("linux"):
        print("SKIP: Q4 file-size fault requires Linux")
