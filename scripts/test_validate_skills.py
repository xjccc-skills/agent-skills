"""Offline passing and mutation fixtures for the first-party distribution gate."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from validate_skills import REQUIRED_SKILLS, ValidationError, validate_repository


class SkillValidationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "fixture"
        self.root.mkdir()
        claude_entries, codex_entries = [], []
        for name, entries in REQUIRED_SKILLS.items():
            manifest = {"name": name, "version": "1.0.0", "skills": "./skills/"}
            for host in ("claude", "codex"):
                self.write(f"{name}/.{host}-plugin/plugin.json", json.dumps(manifest))
            claude_entries.append({**manifest, "source": f"./{name}"})
            codex_entries.append({"name": name, "source": {"source": "local", "path": f"./{name}"}})
            for entry in entries:
                self.write(self.skill_path(name, entry), self.entry(entry))
        self.write(".claude-plugin/marketplace.json", json.dumps({"plugins": claude_entries}))
        self.write(".agents/plugins/marketplace.json", json.dumps({"plugins": codex_entries}))
        self.write("design-system/skills/design-system/agents/openai.yaml", "interface: {}\n")
        self.write("creative-director/skills/cinetic-native/agents/openai.yaml", "interface: {}\n")
        self.write("development-delivery/skills/deliver/agents/openai.yaml",
                   "policy:\n  allow_implicit_invocation: false\n")

    @staticmethod
    def entry(name, description="Explain this skill.", body="Perform the requested workflow."):
        flag = "\ndisable-model-invocation: true" if name == "deliver" else ""
        return f"---\nname: {name}\ndescription: {description}{flag}\n---\n{body}\n"

    @staticmethod
    def skill_path(plugin, skill):
        return f"{plugin}/skills/{skill}/SKILL.md"

    def write(self, relative_path, content):
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def check(self):
        with redirect_stdout(io.StringIO()):
            validate_repository(self.root)

    def assert_invalid(self, message):
        with self.assertRaisesRegex(ValidationError, message):
            self.check()

    def test_healthy_and_multiline_yaml(self):
        self.write(self.skill_path("clean-code", "clean-code"), self.entry(
            "clean-code", ">-\n  Explain this skill\n  on two lines.",
            "# Workflow\n\nRead the [local guide](references/a%20guide.md#setup). "
            "See [a second guide][second].\n\n[second]: references/second.md\n\n"
            "Remote [documentation](https://example.org/reference) and [anchor](#workflow)."
            "\n\n`[not a link](absent.md)`\n\n```md\n[example](absent.md)\n```"
        ))
        self.write("clean-code/skills/clean-code/references/a guide.md", "# Setup\n\nStart here.\n")
        self.write("clean-code/skills/clean-code/references/second.md", "Work safely.\n")
        self.check()

    def test_design_system_requires_metadata(self):
        (self.root / "design-system/skills/design-system/agents/openai.yaml").unlink()
        self.assert_invalid("openai.yaml: missing")

    def test_required_entry_missing(self):
        (self.root / self.skill_path("development-team", "qa-verifier")).unlink()
        self.assert_invalid("required skill missing")

    def test_each_required_entry_rejects_name_only(self):
        for plugin, entries in REQUIRED_SKILLS.items():
            for entry in entries:
                with self.subTest(plugin=plugin, skill=entry):
                    path = self.root / self.skill_path(plugin, entry)
                    original = path.read_text()
                    try:
                        path.write_text(f"---\nname: {entry}\n---\n")
                        self.assert_invalid("description must be a nonempty string")
                    finally:
                        path.write_text(original)

    def test_description_must_be_a_nonempty_string(self):
        for desc in ('""', '"   "', 'null', '42', '[hello]'):
            with self.subTest(description=desc):
                self.write(self.skill_path("clean-code", "clean-code"), self.entry("clean-code", desc))
                self.assert_invalid("description must be a nonempty string")

    def test_empty_comment_and_title_only_bodies(self):
        for body in ("", "   ", "<!-- not instructions -->", "# Title", "---"):
            with self.subTest(body=body):
                self.write(self.skill_path("clean-code", "clean-code"), self.entry("clean-code", body=body))
                self.assert_invalid("empty instruction body")

    def test_malformed_or_duplicate_frontmatter(self):
        for metadata in (
            "name: clean-code\ndescription: [unfinished",
            "name: clean-code\nname: clean-code\ndescription: Explain.",
        ):
            with self.subTest(frontmatter=metadata):
                self.write(self.skill_path("clean-code", "clean-code"), f"---\n{metadata}\n---\nWork.\n")
                self.assert_invalid("invalid YAML frontmatter")

    def test_wrong_skill_name(self):
        self.write(self.skill_path("clean-code", "clean-code"), self.entry("different"))
        self.assert_invalid("name must match its directory")

    def test_missing_link_and_link_in_nested_guide(self):
        path = self.skill_path("clean-code", "clean-code")
        self.write(path, self.entry("clean-code", body="Read [guide](references/guide.md)."))
        self.assert_invalid("missing local reference")
        self.write("clean-code/skills/clean-code/references/guide.md", "Read [nested](nested.md).")
        self.assert_invalid("missing local reference")
        self.write("clean-code/skills/clean-code/references/nested.md", "Instructions.")
        self.check()
        (self.root / "clean-code/skills/clean-code/references/nested.md").write_text("")
        self.assert_invalid("empty instruction body")

    def test_missing_reference_style_and_image_destinations(self):
        for body in (
            "Read [guide][doc].\n\n[doc]: references/guide.md",
            "Use this diagram: ![diagram](references/diagram.png).",
        ):
            with self.subTest(body=body):
                self.write(self.skill_path("clean-code", "clean-code"), self.entry("clean-code", body=body))
                self.assert_invalid("missing local reference")

    def test_cross_skill_reference_valid_inside_plugin(self):
        self.write(self.skill_path("development-delivery", "deliver"), self.entry(
            "deliver", body="Read [workflow](../development-delivery/SKILL.md)."))
        self.check()

    def test_escaping_directory_even_if_target_exists(self):
        self.write("outside.md", "Not distributed with the plugin.")
        for target in ("../../../outside.md", "%2e%2e/%2e%2e/%2e%2e/outside.md"):
            with self.subTest(target=target):
                self.write(self.skill_path("clean-code", "clean-code"), self.entry(
                    "clean-code", body=f"Read [outside]({target})."))
                self.assert_invalid("escapes plugin directory")

    def test_nonportable_absolute_links(self):
        for target in ("/example.md", "file:///example.md", "C:/example.md"):
            with self.subTest(target=target):
                self.write(self.skill_path("clean-code", "clean-code"), self.entry(
                    "clean-code", body=f"Read [file]({target})."))
                self.assert_invalid("nonportable")

    def test_symlink_reference_escape(self):
        outside = self.write("outside.md", "Not within the plugin.")
        link = self.root / "clean-code/skills/clean-code/references/outside.md"
        link.parent.mkdir()
        link.symlink_to(outside)
        self.write(self.skill_path("clean-code", "clean-code"), self.entry(
            "clean-code", body="Read [outside](references/outside.md)."))
        self.assert_invalid("escapes plugin directory")

    def test_claude_deliver_requires_boolean_true(self):
        for wrong in ("", "disable-model-invocation: false\n", 'disable-model-invocation: "true"\n'):
            with self.subTest(flag=wrong):
                self.write(self.skill_path("development-delivery", "deliver"),
                           self.entry("deliver").replace("disable-model-invocation: true\n", wrong))
                self.assert_invalid("Claude must disable automatic invocation")

    def test_codex_deliver_requires_boolean_false(self):
        for wrong in ("policy: {}\n", "policy:\n  allow_implicit_invocation: true\n",
                      'policy:\n  allow_implicit_invocation: "false"\n'):
            with self.subTest(policy=wrong):
                self.write("development-delivery/skills/deliver/agents/openai.yaml", wrong)
                self.assert_invalid("Codex must disable automatic invocation")

    def test_catalog_mismatch_still_fails(self):
        path = self.root / ".agents/plugins/marketplace.json"
        manifest = json.loads(path.read_text())
        manifest["plugins"].pop()
        path.write_text(json.dumps(manifest))
        self.assert_invalid("catalog plugins disagree")

    def test_existing_manifest_contracts_still_fail(self):
        path = self.root / "clean-code/.codex-plugin/plugin.json"
        manifest = json.loads(path.read_text())
        for key, wrong in (("name", "invalid"), ("version", "0.0.0"), ("skills", "../skills/")):
            with self.subTest(key=key):
                path.write_text(json.dumps({**manifest, key: wrong}))
                self.assert_invalid({"name": "name mismatch", "version": "version mismatch",
                                     "skills": "invalid skills entry point"}[key])
        path.write_text(json.dumps(manifest))
        self.check()


if __name__ == "__main__":
    unittest.main()
