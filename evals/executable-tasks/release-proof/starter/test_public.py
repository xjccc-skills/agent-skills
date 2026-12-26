import unittest
from domain import Candidate, Observation, STAGES, assess


CANDIDATE = Candidate("r-17", "1.2.0", "mac", "digest-001")


def ok(stage, candidate=CANDIDATE):
    return Observation(candidate, stage, "pass")


class PublicReleaseTests(unittest.TestCase):
    def test_no_evidence(self):
        self.assertEqual(assess(CANDIDATE, []), "waiting_build")

    def test_build_and_review_do_not_authorize_publication(self):
        evidence = [ok("build"), ok("review")]
        self.assertEqual(assess(CANDIDATE, evidence), "waiting_approval")

    def test_all_stages_in_order(self):
        self.assertEqual(
            assess(CANDIDATE, [ok(stage) for stage in STAGES]),
            "available",
        )


if __name__ == "__main__":
    unittest.main()
