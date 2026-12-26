"""Offline tests of preparation only; never call a model or solver."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import prepare_three_arm as prep


class PreparationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "Fixture")
        self.git("config", "user.email", "fixture@example.invalid")
        for guide in prep.SKILL_ROOTS:
            location = self.repo / guide / "SKILL.md"
            location.parent.mkdir(parents=True)
            location.write_text("Full local guide\n")
        self.git("add", ".")
        self.git("commit", "-qm", "full")
        self.baseline = self.git("rev-parse", "HEAD").strip()
        for guide in prep.SKILL_ROOTS:
            (self.repo / guide / "SKILL.md").write_text("Lean local guide\n")
        self.git("add", ".")
        self.git("commit", "-qm", "lean")
        self.fixtures = self.repo / "fixtures"
        for part, names in (("starter", prep.STARTER_FILES), ("reviewer", prep.REVIEWER_FILES)):
            for file in names:
                location = self.fixtures / "draft-sync" / part / file
                location.parent.mkdir(parents=True, exist_ok=True)
                location.write_text(f"Test content for {part}/{file}\n")
        (self.fixtures / "reviewer-hard-gates.json").write_text(
            json.dumps({"schema_version": 1, "draft-sync": ["test_gate"]})
        )

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.repo), *args], text=True)

    def args(self, **overrides):
        values = dict(
            repo=self.repo,
            fixtures=self.fixtures,
            baseline_ref=self.baseline,
            candidate_ref="HEAD",
            output=self.root / "out",
            case=["draft-sync"],
            repeats=1,
            seed=20261224,
            mode="text",
            host="local-host-v1",
            model="test-model",
            reasoning="test-effort",
            budget="fixed",
            environment="synthetic",
        )
        return argparse.Namespace(**{**values, **overrides})

    def test_three_arms_copy_only_starter_and_selected_guide(self):
        args = self.args()
        self.assertEqual(prep.prepare(args), 3)
        plan = json.loads((args.output / "plan.json").read_text())
        self.assertEqual(plan["schema_version"], 1)
        trials = plan["trials"]
        self.assertEqual({trial["arm"] for trial in trials}, set(prep.ARMS))
        self.assertEqual(len({trial["trial_id"] for trial in trials}), 3)
        self.assertEqual(len({trial["controls"]["fixture_sha256"] for trial in trials}), 1)
        self.assertEqual(len({trial["controls"]["oracle_sha256"] for trial in trials}), 1)
        preparation = json.loads((args.output / "preparation.json").read_text())
        source_hashes = preparation["case_file_sha256"]["draft-sync"]
        self.assertEqual(preparation["reviewer_hard_gates_sha256"],
                         prep.digest((self.fixtures / "reviewer-hard-gates.json").read_bytes()))
        expected_paths = {
            *(f"starter/{file}" for file in prep.STARTER_FILES),
            *(f"reviewer/{file}" for file in prep.REVIEWER_FILES),
        }
        self.assertEqual(set(source_hashes), expected_paths)
        for name in expected_paths:
            self.assertEqual(source_hashes[name], prep.digest((self.fixtures / "draft-sync" / name).read_bytes()))
        for trial in trials:
            path = args.output / "workspaces" / trial["trial_id"]
            self.assertEqual(
                {file.name for file in path.iterdir() if file.is_file()},
                {*prep.STARTER_FILES, "TASK.txt"},
            )
            self.assertFalse(list(path.rglob("test_hidden.py")))
            self.assertFalse(list(path.rglob("reference.py")))
            self.assertFalse(list(path.rglob("preparation.json")))
            self.assertFalse(list(path.rglob("reviewer-hard-gates.json")))
            self.assertEqual((path / "TASK.txt").read_bytes(), prep.PROMPT)
            if trial["arm"] == "none":
                self.assertIsNone(trial["treatment"]["skills_sha256"])
                self.assertFalse((path / "guides").exists())
            else:
                self.assertEqual(len(list((path / "guides").rglob("SKILL.md"))), 2)
            receipt = args.output / "receipts" / trial["trial_id"]
            self.assertTrue((receipt / "observation.template.json").exists())
            self.assertFalse((receipt / "observation.json").exists())
        present_hashes = [t["treatment"]["skills_sha256"] for t in trials if t["arm"] != "none"]
        self.assertNotEqual(*present_hashes)
        self.assertFalse((args.output / "PREPARING").exists())

    def test_project_skills_mode_only_changes_trial_scoped_layout(self):
        args = self.args(mode="project-skills")
        prep.prepare(args)
        plan = json.loads((args.output / "plan.json").read_text())
        self.assertFalse((self.repo / ".agents").exists())
        for trial in plan["trials"]:
            location = args.output / "workspaces" / trial["trial_id"]
            self.assertEqual((location / ".agents/skills").exists(), trial["arm"] != "none")
            self.assertFalse((location / "guides").exists())

    def test_six_repeats_balance_each_arm_position(self):
        blocks = prep.trial_blocks(("draft-sync", "release-proof"), 6, 42)
        self.assertEqual(blocks, prep.trial_blocks(("draft-sync", "release-proof"), 6, 42))
        for case in ("draft-sync", "release-proof"):
            counts = Counter(
                (arm, position)
                for name, _, ordering in blocks if name == case
                for position, arm in enumerate(ordering)
            )
            self.assertEqual(len(counts), 9)
            self.assertEqual(set(counts.values()), {2})

    def test_never_overwrite_existing_output(self):
        args = self.args()
        args.output.mkdir()
        sentinel = args.output / "existing"
        sentinel.write_text("keep")
        with self.assertRaisesRegex(ValueError, "nonexistent"):
            prep.prepare(args)
        self.assertEqual(sentinel.read_text(), "keep")

    def test_reject_output_inside_fixture_or_repo(self):
        args = self.args(output=self.repo / "study")
        with self.assertRaisesRegex(ValueError, "outside"):
            prep.prepare(args)
        self.assertFalse(args.output.exists())

    def test_reject_unsafe_fixture_symlink(self):
        file = self.fixtures / "draft-sync" / "starter" / "README.md"
        file.unlink()
        file.symlink_to(self.fixtures / "draft-sync" / "reviewer" / "reference.py")
        with self.assertRaisesRegex(ValueError, "unsafe"):
            prep.prepare(self.args())

    def test_reject_symlink_in_git_guide_bundle(self):
        guide = self.repo / prep.SKILL_ROOTS[0] / "linked.md"
        guide.symlink_to("SKILL.md")
        self.git("add", ".")
        self.git("commit", "-qm", "linked")
        with self.assertRaisesRegex(ValueError, "Unexpected Git entry"):
            prep.prepare(self.args())

    def test_reject_unchanged_guide_content(self):
        (self.repo / "extra").write_text("Unrelated change\n")
        self.git("add", ".")
        self.git("commit", "-qm", "unrelated")
        previous = self.git("rev-parse", "HEAD~1").strip()
        with self.assertRaisesRegex(ValueError, "identical contents"):
            prep.prepare(self.args(baseline_ref=previous))

    def test_requires_frozen_case_hard_gates(self):
        file = self.fixtures / "reviewer-hard-gates.json"
        file.write_text(json.dumps({"schema_version": 1, "release-proof": ["test_gate"]}))
        with self.assertRaisesRegex(ValueError, "hard gates for draft-sync"):
            prep.prepare(self.args())
        file.unlink()
        with self.assertRaisesRegex(ValueError, "reviewer-hard-gates"):
            prep.prepare(self.args())

    def test_commit_ref_does_not_accept_git_option(self):
        with self.assertRaises(subprocess.CalledProcessError):
            prep.prepare(self.args(candidate_ref="--help"))


if __name__ == "__main__":
    unittest.main()
