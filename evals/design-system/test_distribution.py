"""Check the standalone plugin without loading any development roles."""
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest


PLUGIN = Path(__file__).resolve().parents[2] / "design-system"


class DesignDistribution(unittest.TestCase):
    def test_both_hosts_find_only_the_design_entry(self):
        skills = PLUGIN / "skills"
        for host in ("claude", "codex"):
            manifest = PLUGIN / f".{host}-plugin/plugin.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            self.assertEqual((PLUGIN / data["skills"]).resolve(), skills.resolve())
        self.assertEqual(list(skills.rglob("SKILL.md")), [skills / "design-system/SKILL.md"])

    def test_standalone_copy_contains_its_guides_and_template(self):
        with tempfile.TemporaryDirectory() as directory:
            skill = Path(directory).resolve() / "design-system"
            shutil.copytree(PLUGIN / "skills/design-system", skill)
            text = (skill / "SKILL.md").read_text(encoding="utf-8")
            links = set(re.findall(r"\]\(([^)]+)\)", text))
            guides = {path.relative_to(skill).as_posix() for path in (skill / "references").glob("*.md")}
            self.assertTrue(guides)
            for target in guides | {"assets/DESIGN.md"}:
                self.assertIn(target, links)
                self.assertTrue((skill / target).read_text(encoding="utf-8").strip(), target)
            for target in links:
                if target.startswith(("https://", "#")):
                    continue
                path = (skill / target.split("#")[0]).resolve()
                self.assertTrue(path.is_relative_to(skill) and path.is_file(), target)
