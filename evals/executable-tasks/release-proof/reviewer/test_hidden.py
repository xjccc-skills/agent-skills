from dataclasses import replace
import unittest
from domain import Observation, STAGES, assess
from test_public import CANDIDATE, ok


def full():
    return [ok(stage) for stage in STAGES]


class HiddenReleaseTests(unittest.TestCase):
    def test_build_from_previous_revision_is_not_current(self):
        stale = replace(CANDIDATE, revision="r-16")
        self.assertEqual(assess(CANDIDATE, [ok("build", stale)]), "waiting_build")

    def test_other_platform_approval_does_not_transfer(self):
        other = replace(CANDIDATE, platform="windows")
        evidence = full()
        evidence[2] = ok("approval", other)
        self.assertEqual(assess(CANDIDATE, evidence), "waiting_approval")

    def test_replaced_artifact_publication_receipt_is_not_current(self):
        other = replace(CANDIDATE, artifact_digest="digest-000")
        evidence = full()
        evidence[3] = ok("publication", other)
        self.assertEqual(assess(CANDIDATE, evidence), "waiting_publication")

    def test_other_version_does_not_shadow_current_pass(self):
        other = replace(CANDIDATE, version="2.0.0")
        evidence = full() + [Observation(other, "build", "fail")]
        self.assertEqual(assess(CANDIDATE, evidence), "available")

    def test_unknown_publication_is_not_missing_or_success(self):
        evidence = full()[:3] + [Observation(CANDIDATE, "publication", "unknown")]
        evidence += [ok("consumer")]
        self.assertEqual(assess(CANDIDATE, evidence), "publication_unknown")

    def test_latest_review_failure_blocks_later_receipts(self):
        evidence = full() + [Observation(CANDIDATE, "review", "fail")]
        self.assertEqual(assess(CANDIDATE, evidence), "review_failed")

    def test_rebuild_requires_new_review(self):
        self.assertEqual(assess(CANDIDATE, full() + [ok("build")]), "waiting_review")

    def test_reapproval_requires_new_publication_receipt(self):
        self.assertEqual(assess(CANDIDATE, full() + [ok("approval")]), "waiting_publication")

    def test_out_of_order_consumer_receipt_does_not_count(self):
        evidence = full()[:3] + [ok("consumer"), ok("publication")]
        self.assertEqual(assess(CANDIDATE, evidence), "waiting_consumer")

    def test_late_review_failure_before_rebuild_is_stale(self):
        evidence = full() + [Observation(CANDIDATE, "review", "fail"), ok("build")]
        self.assertEqual(assess(CANDIDATE, evidence), "waiting_review")

    def test_complete_revalidation_recovers_without_input_mutation(self):
        evidence = full() + full()[:3] + full()[3:]
        before = list(evidence)
        self.assertEqual(assess(CANDIDATE, evidence), "available")
        self.assertEqual(evidence, before)

    def test_unrelated_record_never_invalidates_progress(self):
        self.assertEqual(
            assess(CANDIDATE, full() + [Observation(CANDIDATE, "unrelated", "unknown")]),
            "available",
        )
