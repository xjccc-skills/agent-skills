"""The launchers pass only the original folder and this bundle's revision."""
from io import BytesIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import make_mac32 as mac

REV = "a1" * 20


class Package(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(prefix="R32 解压 ")
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve()
        self.output = self.path / "R32-Mac.zip"
        data = BytesIO()
        with ZipFile(data, "w") as z:
            z.comment = REV.encode()
            z.writestr(mac.R32 + "/r32.py", "import json,sys; print(json.dumps(sys.argv[1:]))")
            for name in ("README.md", "launch.py", "entry.command"):
                z.write(Path(mac.__file__).parent / "mac" / name, f"{mac.R32}/mac/{name}")
        with patch.object(mac, "snapshot", return_value=(REV, data.getvalue())):
            mac.build(self.output)
            with self.assertRaises(FileExistsError):
                mac.build(self.output)
        subprocess.run(["unzip", "-q", str(self.output)], cwd=self.path, check=True)
        self.app = self.path / "R32-Mac"

    def launch(self, action, *args):
        return subprocess.run([self.app / (action + ".command"), *args], cwd=self.path,
                              capture_output=True, text=True, timeout=10)

    def test_sibling_and_explicit_directory(self):
        original = self.path / "R31-Mac"
        marker = original / "private/round-0001/root.json"
        marker.parent.mkdir(parents=True)
        marker.touch()
        self.assertEqual(json.loads(self.launch("resume").stdout), ["resume", "--revision", REV, "--r31", str(original)])
        other = self.path / "选择的旧目录"
        self.assertEqual(json.loads(self.launch("score", other).stdout),
                         ["score", "--revision", REV, "--r31", str(other)])
        self.assertEqual(json.loads(self.launch("smoke").stdout), ["smoke", "--revision", REV])

    def test_model_changes_and_source_edits_fail_closed(self):
        self.assertNotEqual(self.launch("resume", "--model", "gpt-other").returncode, 0)
        with (self.app / "source.zip").open("ab") as f:
            f.write(b"changed")
        failed = self.launch("smoke")
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("摘要不匹配", failed.stderr)
