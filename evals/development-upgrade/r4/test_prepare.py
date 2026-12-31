"""Verify the moderator output without running any submitted code."""
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import prepare


class Bundle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.target = Path(tmp.name) / "bundle"
        prepare.build(cls.target)
        cls.cases = json.loads((prepare.HERE / "cases.json").read_text(encoding="utf-8"))
        cls.sources = prepare.read_pins()

    def test_only_current_task_and_selected_guides(self):
        self.assertEqual(set(self.cases), {"K2", "M7", "R6", "Q4", "T9"})
        for code, case in self.cases.items():
            for arm in ("空白", "R2", "R3"):
                with self.subTest(task=code, arm=arm):
                    folder = self.target / "sessions" / code / arm
                    chat = (folder / "chat.txt").read_text(encoding="utf-8")
                    expected = dict(case["files"])
                    for path, content in self.sources.get(arm, {}).items():
                        if code == "T9" or path.startswith(("clean-code/", "development-delivery/")) or path == "LICENSE":
                            expected["guides/" + path] = content
                    with zipfile.ZipFile(folder / "project.zip") as project:
                        self.assertCountEqual(project.namelist(), [*expected, "TASK.txt"])
                        task = project.read("TASK.txt").decode()
                        for path, content in expected.items():
                            self.assertEqual(project.read(path), content.encode())
                    for text in (chat, task):
                        self.assertIn(case["goal"], text)
                        for marker in ("judge/", "probe.py", "评分答案", "R2", "R3"):
                            self.assertNotIn(marker, text)
                    self.assertEqual(chat.count("name: clean-code\n"), int(arm != "空白"))
                    self.assertEqual(chat.count("name: development-team\n"), int(code == "T9" and arm != "空白"))

    def test_html_and_files_match(self):
        html = (self.target / "盲测发题与对照.html").read_text(encoding="utf-8")
        bank, _ = json.JSONDecoder().raw_decode(html.split("const bank=", 1)[1])
        for code in self.cases:
            for arm in ("空白", "R2", "R3"):
                chat, task, encoded = bank[code][arm]
                folder = self.target / "sessions" / code / arm
                self.assertEqual(chat.strip(), (folder / "chat.txt").read_text(encoding="utf-8").strip())
                self.assertEqual(base64.b64decode(encoded), (folder / "project.zip").read_bytes())
                with zipfile.ZipFile(folder / "project.zip") as archive:
                    self.assertEqual(task.encode(), archive.read("TASK.txt"))
        for placeholder in ("__BANK__", "__APP__", "__LICENSE__"):
            self.assertNotIn(placeholder, html)

    def test_checksums_and_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            prepare.build(self.target)
        manifest = self.target / "SHA256SUMS"
        for line in manifest.read_text(encoding="utf-8").splitlines():
            digest, name = line.split("  ", 1)
            self.assertEqual(hashlib.sha256((self.target / name).read_bytes()).hexdigest(), digest)

    def test_missing_history_is_not_replaced_by_current_skills(self):
        with patch("prepare.subprocess.run") as run:
            run.return_value.returncode = 1
            with self.assertRaisesRegex(ValueError, "缺少本地"):
                prepare.read_pins()
