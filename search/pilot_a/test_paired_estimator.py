import unittest

from search.pilot_a.archive_coverage import ArchiveCoverageResult
from search.pilot_a.paired import RUN_STATUSES
from search.pilot_a.paired_estimator import (
    ESTIMATOR_SCHEMA,
    PairedEstimatorError,
    estimate_paired_blocks,
)
from search.pilot_a.test_block_analysis import ARCHIVE_DIGEST, MANIFEST_DIGEST, _artifact, _pair


class PairedEstimatorTests(unittest.TestCase):
    def _coverage(
        self,
        *,
        complete=True,
        expected_records=12,
        manifest_digest=MANIFEST_DIGEST,
        archive_digest=ARCHIVE_DIGEST,
    ):
        return ArchiveCoverageResult(
            manifest_digest=manifest_digest,
            archive_digest=archive_digest,
            coverage_digest=MANIFEST_DIGEST,
            split="development",
            expected_records=expected_records,
            observed_records=expected_records if complete else expected_records - 1,
            missing_keys=() if complete else (("method-a", "block-6", "seed-1"),),
            extra_keys=(),
            by_status={status: (expected_records if status == "completed" else 0) for status in RUN_STATUSES},
        )

    def _six_blocks(self, differences):
        return _artifact(*(
            _pair(
                block_id=f"block-{index}",
                outcome_a=0.5 + difference,
                outcome_b=0.5,
            )
            for index, difference in enumerate(differences)
        ))

    def test_complete_bound_artifact_emits_canonical_paired_median_and_equivalence(self):
        artifact = self._six_blocks((0.01, -0.01, 0.02, -0.02, 0.0, 0.01))
        result = estimate_paired_blocks(artifact, self._coverage(), independent_units_attested=True)
        value = result.to_canonical()
        self.assertEqual(value["schema"], ESTIMATOR_SCHEMA)
        self.assertEqual(value["targetBlockCount"], 6)
        self.assertEqual(value["pairedCoverage"], 1.0)
        self.assertAlmostEqual(value["pairedEffect"], 0.005)
        self.assertAlmostEqual(value["interval"][0], -0.02)
        self.assertAlmostEqual(value["interval"][1], 0.02)
        self.assertEqual(value["uncertaintyMethod"], "paired-sign-interval-v1")
        self.assertEqual(value["practicalEquivalence"], "equivalent_within_margin")
        self.assertEqual(value["state"], "estimated")
        self.assertEqual(value["estimatorDigest"], result.estimator_digest)

    def test_incomplete_archive_or_digest_binding_fails_closed(self):
        artifact = self._six_blocks((0.0,) * 6)
        with self.assertRaisesRegex(PairedEstimatorError, "must be complete"):
            estimate_paired_blocks(artifact, self._coverage(complete=False), independent_units_attested=True)
        with self.assertRaisesRegex(PairedEstimatorError, "two records per paired block"):
            estimate_paired_blocks(
                self._six_blocks((0.0,) * 5),
                self._coverage(),
                independent_units_attested=True,
            )
        with self.assertRaisesRegex(PairedEstimatorError, "archive digest"):
            estimate_paired_blocks(
                artifact,
                self._coverage(archive_digest=MANIFEST_DIGEST),
                independent_units_attested=True,
            )

    def test_failures_remain_in_denominator_and_force_inconclusive(self):
        failed = _pair(
            block_id="failed",
            status_a="failed",
            outcome_a=None,
            included=False,
            exclusion_reason="run failed",
        )
        artifact = self._six_blocks((0.0,) * 5)
        artifact = _artifact(*artifact.pairs, failed)
        result = estimate_paired_blocks(artifact, self._coverage(), independent_units_attested=True)
        self.assertEqual(result.target_block_count, 6)
        self.assertEqual(result.paired_coverage_numerator, 5)
        self.assertEqual(result.paired_coverage_denominator, 6)
        self.assertEqual(result.paired_effect, None)
        self.assertEqual(result.state, "inconclusive")
        self.assertEqual(result.practical_equivalence, "not_assessed")

    def test_independence_and_sample_size_limit_are_explicit(self):
        artifact = _artifact(*(_pair(block_id=f"b-{i}") for i in range(5)))
        assumption_result = estimate_paired_blocks(
            artifact, self._coverage(expected_records=10), independent_units_attested=False
        )
        self.assertEqual(assumption_result.state, "inconclusive")
        self.assertEqual(assumption_result.reason, "independence_assumption_not_attested")

        small_sample = estimate_paired_blocks(
            artifact, self._coverage(expected_records=10), independent_units_attested=True
        )
        self.assertEqual(small_sample.state, "inconclusive")
        self.assertAlmostEqual(small_sample.paired_effect, 0.2)
        self.assertIsNone(small_sample.interval)
        self.assertEqual(small_sample.practical_equivalence, "inconclusive")

    def test_noncomplete_or_wrong_type_coverage_rejected(self):
        with self.assertRaisesRegex(PairedEstimatorError, "ArchiveCoverageResult"):
            estimate_paired_blocks(_artifact(), object(), independent_units_attested=True)


if __name__ == "__main__":
    unittest.main()
