"""Exercise the distributed Mac launchers with a temporary, offline stand-in for r31.py."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import make_mac31 as mac

COMMIT = "ab" * 20
STUB = """
import json
from pathlib import Path
import sys
print(json.dumps([str(Path.cwd()), __file__, sys.dont_write_bytecode, sys.argv[1:]]))
sys.exit(7 if sys.argv[1] == "repair" else 0)
"""


def source_fixture():
    data = BytesIO()
    templates = Path(__file__).resolve().parent / "mac"
    with ZipFile(data, "w") as archive:
        archive.comment = COMMIT.encode()
        archive.writestr(f"{mac.R31}/r31.py", STUB)
        for name in ("launch.py", "entry.command", "README.md"):
            archive.writestr(f"{mac.R31}/mac/{name}", (templates / name).read_bytes())
    return data.getvalue()


class MacPackage(TestCase):
    def setUp(self):
        folder = TemporaryDirectory(prefix="r31 mac 测试 ")
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.output = self.base / "R31-Mac.zip"
        self.root = self.base / "R31-Mac"
        self.source = source_fixture()

    def unpack(self):
        with patch.object(mac, "snapshot", return_value=(COMMIT, self.source)):
            mac.build(self.output)
        with ZipFile(self.output) as package:
            package.extractall(self.base)
            for info in package.infolist():
                (self.base / info.filename).chmod(info.external_attr >> 16)

    def launch(self, action, *args):
        return subprocess.run([self.root / f"{action}.command", *args], cwd=self.base,
                              capture_output=True, text=True, timeout=20)

    def test_selected_commit_and_packaged_files(self):
        with patch.object(subprocess, "check_output", side_effect=[COMMIT + "\n", self.source]) as git:
            self.assertEqual(mac.build(self.output, "release"), COMMIT)
        resolve, archive = [call.args[0] for call in git.call_args_list]
        self.assertEqual(resolve[-1], "release^{commit}")
        self.assertEqual(archive[:5], ["git", "archive", "--format=zip", COMMIT, "--"])
        with ZipFile(self.output) as package:
            self.assertEqual(package.comment, COMMIT.encode())
            names = {"source.zip", "launch.py", "README.md", "SHA256SUMS",
                     "run.command", "score.command", "repair.command", "smoke.command"}
            self.assertCountEqual(package.namelist(), ["R31-Mac/" + name for name in names])
            self.assertIn(COMMIT.encode(), package.read("R31-Mac/README.md"))
            self.assertEqual(package.read("R31-Mac/source.zip"), self.source)
            sums = package.read("R31-Mac/SHA256SUMS").decode().splitlines()
            for name in names - {"SHA256SUMS"}:
                info = package.getinfo("R31-Mac/" + name)
                self.assertEqual(bool((info.external_attr >> 16) & 0o111), name.endswith(".command"))
                self.assertIn(f"{sha256(package.read(info)).hexdigest()}  {name}", sums)

    def test_all_entry_points_keep_state_beside_launcher_and_remove_source(self):
        self.unpack()
        for action in ("run", "score", "repair", "smoke"):
            with self.subTest(action=action):
                args = ["--model", "gpt-example"] if action in ("run", "repair") else []
                result = self.launch(action, *args)
                self.assertEqual(result.returncode, 7 if action == "repair" else 0, result.stderr)
                cwd, script, no_bytecode, argv = json.loads(result.stdout)
                self.assertEqual(cwd, str(self.root))
                self.assertTrue(no_bytecode)
                self.assertEqual(argv, [action, "--revision", COMMIT, *args])
                self.assertTrue(script.endswith(f"/{mac.R31}/r31.py"))
                self.assertFalse(Path(script).exists())
        self.assertFalse((self.root / "__pycache__").exists())

    def test_source_hash_revision_and_offline_mode_fail_closed(self):
        self.unpack()
        self.assertNotEqual(self.launch("score", "--model", "gpt-other").returncode, 0)
        self.assertNotEqual(self.launch("run", "--revision", "0" * 40).returncode, 0)
        launcher = self.root / "launch.py"
        launcher.write_bytes(launcher.read_bytes().replace(COMMIT.encode(), b"0" * 40))
        mismatch = self.launch("smoke")
        self.assertIn("Git 提交不符", mismatch.stderr)
        self.assertEqual(mismatch.stdout, "")
        (self.root / "source.zip").write_bytes(self.source + b"changed")
        damaged = self.launch("run")
        self.assertIn("SHA-256 不符", damaged.stderr)
        self.assertEqual(damaged.stdout, "")

    def test_mismatch_and_partial_write_do_not_publish_or_overwrite(self):
        with patch.object(mac, "snapshot", return_value=("0" * 40, self.source)):
            with self.assertRaises(ValueError):
                mac.build(self.output)
        with patch.object(mac, "snapshot", return_value=(COMMIT, self.source)):
            with patch.object(ZipFile, "writestr", side_effect=OSError("write failed")):
                with self.assertRaises(OSError):
                    mac.build(self.output)
            self.assertFalse(self.output.exists())
            self.output.write_bytes(b"existing")
            with self.assertRaises(FileExistsError):
                mac.build(self.output)
            self.assertEqual(self.output.read_bytes(), b"existing")
