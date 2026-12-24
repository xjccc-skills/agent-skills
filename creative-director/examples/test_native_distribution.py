"""Check the consumer-visible native package without model, network or media access."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest


PLUGIN = Path(__file__).resolve().parents[1]


class NativeDistributionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name) / "Creative Director"
        shutil.copytree(PLUGIN, self.root)
        self.skill = self.root / "skills/cinetic-native"

    def test_hosts_publish_only_cinetic_native(self):
        for host in ("codex", "claude"):
            with self.subTest(host=host):
                manifest = self.root / f".{host}-plugin/plugin.json"
                plugin = json.loads(manifest.read_text())
                self.assertEqual(plugin["name"], "creative-director")
                skills = (self.root / plugin["skills"]).resolve()
                self.assertEqual(skills, (self.root / "skills").resolve())
                self.assertEqual(list(skills.rglob("SKILL.md")), [(self.skill / "SKILL.md").resolve()])

    def test_guides_and_adapter_resolve_inside_plugin(self):
        notice = self.root / "THIRD_PARTY_NOTICES.md"
        license_file = self.root / "vendor/cinetic-studio/LICENSE.txt"
        inventory = self.skill / "references/upstream-pin.json"
        pin = json.loads(inventory.read_text())
        source = f"https://github.com/{pin['repository']}/tree/{pin['commit']}"
        guides = [self.root / "README.md", self.root / "README.zh-CN.md"]
        entry = self.skill / "SKILL.md"
        docs = [*guides, entry, notice, *self.skill.glob("references/*.md")]
        links = {}
        for doc in docs:
            targets = re.findall(r"\]\(([^)]+)\)", doc.read_text())
            links[doc] = set()
            for target in targets:
                if target.startswith(("https://", "#")):
                    continue
                path = (doc.parent / target.split("#")[0]).resolve()
                self.assertTrue(path.is_relative_to(self.root.resolve()), (doc, target))
                self.assertTrue(path.exists(), (doc, target))
                links[doc].add(path)
        for doc in [*guides, entry]:
            self.assertIn(notice.resolve(), links[doc])
        self.assertIn(license_file.resolve(), links[notice])
        self.assertIn(inventory.resolve(), links[notice])
        upstream = re.findall(r"\]\((https://[^)]+)\)", notice.read_text())
        for directory in ("cinetic-studio", "cinetic"):
            self.assertIn(f"{source}/skills/{directory}", upstream)
        for guide in ("creative-review.md", "runtime.md"):
            self.assertIn((self.skill / "references" / guide).resolve(), links[entry])

    def test_offline_cli_detects_license_loss_in_installed_copy(self):
        def probe():
            result = subprocess.run(
                [sys.executable, "-B", str(self.skill / "scripts/preflight.py"), "studio"],
                cwd=self.root.parent, capture_output=True, text=True, timeout=45,
            )
            return result.returncode, json.loads(result.stdout)

        status, report = probe()
        self.assertTrue(report["sourceVerified"])
        self.assertEqual(status, 0 if report["preflightPassed"] else 2)
        self.assertFalse(report["productionReady"])
        license_file = self.root / "vendor/cinetic-studio/LICENSE.txt"
        license_file.unlink()
        status, report = probe()
        self.assertEqual(status, 2)
        self.assertFalse(report["sourceVerified"])
        self.assertFalse(report["preflightPassed"])
        self.assertIn("LICENSE.txt", report["sourceErrors"])


if __name__ == "__main__":
    unittest.main()
