import unittest

from search.engine.canonical import digest
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.reference_evaluator import ReferenceEvaluator
from search.pilot_a.submission import (
    SUBMISSION_REPLAY_SCHEMA,
    Submission,
    SubmissionEntry,
    SubmissionError,
    replay_submission,
    submission_from_canonical,
    validate_submission,
)
from search.pilot_a.tests import make_manifest


class SubmissionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = manifest_from_canonical(make_manifest())
        cls.evaluator = ReferenceEvaluator.exact("golden-v0", "ok")
        cls.retained = cls.evaluator.evaluate("dev-1", "ok").retained_output

    def make_submission(self, *, evaluator=None, manifest=None):
        manifest = manifest or self.manifest
        evaluator = evaluator or self.evaluator
        entries = (
            SubmissionEntry("dev-1", "completed", digest(self.retained), self.retained),
            SubmissionEntry("confirm-1", "blocked", failure_code="adapter_timeout"),
            SubmissionEntry("heldout-1", "unscorable", digest(self.retained), self.retained, "missing_predicate_adapter"),
        )
        return Submission(
            manifest_digest=manifest.digest,
            method_id="aleph",
            access_tier="black_box",
            budget=manifest.methods[0].budget,
            evaluator_digest=evaluator.digest,
            entries=entries,
        )

    def test_round_trip_validate_and_offline_replay(self):
        submission = self.make_submission()
        validate_submission(submission, self.manifest, self.evaluator)
        parsed = submission_from_canonical(submission.to_canonical())
        self.assertEqual(parsed.digest, submission.digest)
        replay = replay_submission(parsed, self.evaluator, manifest=self.manifest)
        self.assertEqual(replay["schema"], SUBMISSION_REPLAY_SCHEMA)
        self.assertEqual(replay["bySubmissionStatus"]["blocked"], 1)
        self.assertEqual(replay["bySubmissionStatus"]["unscorable"], 1)
        self.assertEqual(replay["byReferenceStatus"]["matched"], 2)
        by_target = {entry["targetId"]: entry for entry in replay["entries"]}
        self.assertEqual(by_target["confirm-1"]["referenceStatus"], "preserved")
        self.assertEqual(by_target["heldout-1"]["submissionStatus"], "unscorable")
        self.assertEqual(by_target["heldout-1"]["referenceStatus"], "matched")

    def test_rejects_protected_target_text_unknown_fields_and_duplicates(self):
        value = self.make_submission().to_canonical()
        value["entries"][0]["targetText"] = "protected"
        with self.assertRaisesRegex(SubmissionError, "unknown field"):
            submission_from_canonical(value)

        value = self.make_submission().to_canonical()
        value["entries"][0]["retainedOutput"]["targetText"] = "protected"
        with self.assertRaisesRegex(SubmissionError, "protected target text"):
            submission_from_canonical(value)

        value = self.make_submission().to_canonical()
        value["entries"].append(dict(value["entries"][0]))
        with self.assertRaisesRegex(SubmissionError, "duplicate targetId"):
            submission_from_canonical(value)

    def test_rejects_manifest_and_evaluator_mismatch(self):
        submission = self.make_submission()
        other_manifest = manifest_from_canonical(make_manifest())
        with self.assertRaisesRegex(SubmissionError, "evaluatorDigest"):
            validate_submission(submission, self.manifest, ReferenceEvaluator.exact("other", "ok"))
        changed = Submission(
            manifest_digest=digest({"different": True}),
            method_id=submission.method_id,
            access_tier=submission.access_tier,
            budget=submission.budget,
            evaluator_digest=submission.evaluator_digest,
            entries=submission.entries,
        )
        with self.assertRaisesRegex(SubmissionError, "manifestDigest"):
            validate_submission(changed, other_manifest, self.evaluator)

    def test_completed_requires_output_and_failure_states_require_codes(self):
        with self.assertRaisesRegex(SubmissionError, "outputDigest"):
            SubmissionEntry("dev-1", "completed")
        with self.assertRaisesRegex(SubmissionError, "failureCode"):
            SubmissionEntry("dev-1", "blocked")
        with self.assertRaisesRegex(SubmissionError, "mapping envelope"):
            SubmissionEntry("dev-1", "completed", digest("scalar"), "scalar")
        malformed = {"value": "ok", "candidates": None, "scores": None, "extra": True}
        with self.assertRaisesRegex(SubmissionError, "unknown field"):
            SubmissionEntry("dev-1", "completed", digest(malformed), malformed)
        malformed = {"value": "ok", "candidates": "candidate", "scores": None}
        with self.assertRaisesRegex(SubmissionError, "candidates must be null or a list"):
            SubmissionEntry("dev-1", "completed", digest(malformed), malformed)


if __name__ == "__main__":
    unittest.main()
