"""Exercise the real shell, launch.py and ZIP layout against a local stand-in."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import make_mac36 as mac

REV = "a3" * 20
STUB = """import json, os, sys
flags = sys.flags
print(json.dumps([os.getcwd(), sys.argv[1:], flags.ignore_environment, flags.no_user_site, flags.dont_write_bytecode]))
sys.exit(2 if sys.argv[1] == 'run' else 0)
"""


def source():
    data = BytesIO()
    with ZipFile(data, "w") as z:
        z.comment = REV.encode()
        directory = ZipInfo(mac.R36 + "/")
        directory.external_attr = 0o040755 << 16
        z.writestr(directory, "")
        z.writestr(mac.R36 + "/r36.py", STUB)
        for name in (mac.ENTRY, mac.R36 + "/mac/launch.py", mac.R36 + "/mac/README.md"):
            z.write(mac.ROOT / name, name)
    return data.getvalue()


class MacPackage(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="R36 解压 ")
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve()
        self.output = self.path / "R36-Mac.zip"
        self.app = self.path / "R36-Mac"
        self.data = source()
        with patch.object(mac, "snapshot", return_value=(REV, self.data)):
            self.assertEqual(mac.build(self.output), REV)
        subprocess.run(["unzip", "-q", str(self.output)], cwd=self.path, check=True)

    def launch(self, action, *extra):
        return subprocess.run([self.app / (action + ".command"), *extra], cwd=self.path,
                              capture_output=True, text=True, timeout=10)

    def test_entry_points_pin_version_directory_flags_and_exit_code(self):
        for action in ("run", "score", "smoke"):
            with self.subTest(action=action):
                result = self.launch(action)
                self.assertEqual(result.returncode, 2 if action == "run" else 0, result.stderr)
                self.assertEqual(json.loads(result.stdout), [str(self.app), [action, "--revision", REV], 1, 1, 1])

    def test_archive_contents_permissions_and_checksums(self):
        entries = {"run.command", "score.command", "smoke.command", "README.md", "source.zip", "launch.py"}
        self.assertEqual({p.name for p in self.app.iterdir()}, entries | {"SHA256SUMS"})
        self.assertEqual((self.app / "source.zip").read_bytes(), self.data)
        readme = (self.app / "README.md").read_text(encoding="utf-8")
        self.assertIn(REV, readme)
        self.assertIn("R36-Analysis.zip", readme)
        self.assertIn("R36-Diff.json", readme)
        self.assertIn("R36-issued.json", readme)
        self.assertIn("24 份", readme)
        self.assertIn("stability.csv", readme)
        self.assertIn("3 轮", readme)
        self.assertNotIn("@REVISION@", readme)
        published = set((self.app / "SHA256SUMS").read_text(encoding="ascii").splitlines())
        self.assertEqual(published, {f"{sha256((self.app / name).read_bytes()).hexdigest()}  {name}"
                                     for name in entries})
        for name in entries:
            self.assertEqual(os.access(self.app / name, os.X_OK), name.endswith(".command"))

    def test_wrong_revision_and_existing_output(self):
        with self.assertRaises(ValueError):
            mac.package_files("0" * 40, self.data)
        self.output.write_bytes(b"keep")
        with patch.object(mac, "snapshot", return_value=(REV, self.data)), self.assertRaises(FileExistsError):
            mac.build(self.output)
        self.assertEqual(self.output.read_bytes(), b"keep")

    def test_records_rejected_even_if_injected_into_an_archive(self):
        for name in ("history/README.md", "private/answer.txt", "R36-issued.json", "R36-Diff.json",
                     "R36-Analysis.zip", "events.json", "stability.csv", "samples.csv", "raw.jsonl", "review.log",
                     "PRIVATE/name.txt", "R36-Diff.JSON"):
            with self.subTest(name=name):
                buf = BytesIO(self.data)
                with ZipFile(buf, "a") as z:
                    z.writestr(f"{mac.R36}/{name}", "sentinel")
                with self.assertRaisesRegex(ValueError, "测试记录"):
                    mac.package_files(REV, buf.getvalue())

    def test_unsafe_source_members_rejected_before_publish(self):
        link = ZipInfo(mac.R36 + "/link")
        link.external_attr = 0o120777 << 16
        for name in ("../entry", "/abs", "bad\\path", "unsafe//member", "volume:name",
                     mac.R36 + "/R36.PY", link):
            with self.subTest(name=name):
                buf = BytesIO(self.data)
                with ZipFile(buf, "a") as z:
                    z.writestr(name, "sentinel")
                with self.assertRaisesRegex(ValueError, "源码路径"):
                    mac.package_files(REV, buf.getvalue())

    def test_old_state_rejected_before_run_or_replay(self):
        for name in ("R31-Analysis.zip", "R32-issued-012345.json", "R33-issued.json", "R34-Analysis.zip",
                     "R34-issued.json", "R35-issued.json", "R35-Analysis.zip", "r35-ANALYSIS.zip"):
            with self.subTest(name=name):
                record = self.app / name
                record.write_bytes(b"keep")
                for action in ("run", "score"):
                    result = self.launch(action)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(result.stdout, "")
                    self.assertIn("往轮记录", result.stderr)
                self.assertEqual(record.read_bytes(), b"keep")
                record.unlink()

    def test_offline_smoke_does_not_use_or_modify_old_state(self):
        old = self.app / "R35-issued.json"
        old.write_bytes(b"keep")
        result = self.launch("smoke")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(old.read_bytes(), b"keep")
        self.assertFalse((self.app / "private").exists())

    def test_version_override_and_source_edits_stop_before_execution(self):
        for extra in (("--model", "gpt-other"), ("--revision", "0" * 40), ("another-dir",)):
            failed = self.launch("run", *extra)
            self.assertNotEqual(failed.returncode, 0)
            self.assertEqual(failed.stdout, "")
        with (self.app / "source.zip").open("ab") as f:
            f.write(b"changed")
        failed = self.launch("score")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("摘要不匹配", failed.stderr)
