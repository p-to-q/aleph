import unittest

from search.pilot_a.archive_coverage import ArchiveCoverageResult, ArchiveCoverageSpec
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
        pair_count=6,
        complete=True,
        method_ids=("method-a", "method-b"),
        manifest_digest=MANIFEST_DIGEST,
        archive_digest=ARCHIVE_DIGEST,
    ):
        spec = ArchiveCoverageSpec(
            split="development",
            method_ids=method_ids,
            seeds=("seed-1",),
            target_ids=tuple(f"target-{index}" for index in range(pair_count)),
        )
        expected_records = spec.expected_count
        result = ArchiveCoverageResult(
            manifest_digest=manifest_digest,
            archive_digest=archive_digest,
            coverage_digest=spec.digest,
            split="development",
            expected_records=expected_records,
            observed_records=expected_records if complete else expected_records - 1,
            missing_keys=() if complete else ((method_ids[0], "target-0", "seed-1"),),
            extra_keys=(),
            by_status={status: (expected_records if status == "completed" else 0) for status in RUN_STATUSES},
        )
        return result, spec

    def _estimate(
        self,
        artifact,
        *,
        complete=True,
        method_ids=("method-a", "method-b"),
        independent_units_attested=True,
        archive_digest=ARCHIVE_DIGEST,
    ):
        coverage, coverage_spec = self._coverage(
            pair_count=len(artifact.pairs),
            complete=complete,
            method_ids=method_ids,
            archive_digest=archive_digest,
        )
        return estimate_paired_blocks(
            artifact,
            coverage,
            coverage_spec,
            independent_units_attested=independent_units_attested,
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
        result = self._estimate(artifact)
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
            self._estimate(artifact, complete=False)
        with self.assertRaisesRegex(PairedEstimatorError, "archive digest"):
            self._estimate(artifact, archive_digest=MANIFEST_DIGEST)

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
        result = self._estimate(artifact)
        self.assertEqual(result.target_block_count, 6)
        self.assertEqual(result.paired_coverage_numerator, 5)
        self.assertEqual(result.paired_coverage_denominator, 6)
        self.assertEqual(result.paired_effect, None)
        self.assertEqual(result.state, "inconclusive")
        self.assertEqual(result.practical_equivalence, "not_assessed")

    def test_independence_and_sample_size_limit_are_explicit(self):
        artifact = _artifact(*(_pair(block_id=f"b-{i}") for i in range(5)))
        assumption_result = self._estimate(artifact, independent_units_attested=False)
        self.assertEqual(assumption_result.state, "inconclusive")
        self.assertEqual(assumption_result.reason, "independence_assumption_not_attested")

        small_sample = self._estimate(artifact)
        self.assertEqual(small_sample.state, "inconclusive")
        self.assertAlmostEqual(small_sample.paired_effect, 0.2)
        self.assertIsNone(small_sample.interval)
        self.assertEqual(small_sample.practical_equivalence, "inconclusive")

    def test_extra_methods_are_allowed_only_with_pair_specific_scope_evidence(self):
        artifact = self._six_blocks((0.0,) * 6)
        result = self._estimate(artifact, method_ids=("method-a", "method-b", "method-extra"))
        self.assertEqual(result.paired_coverage, 1.0)

        coverage, spec = self._coverage(pair_count=6, method_ids=("method-a", "method-extra"))
        with self.assertRaisesRegex(PairedEstimatorError, "include both compared methods"):
            estimate_paired_blocks(artifact, coverage, spec, independent_units_attested=True)

    def test_noncomplete_or_wrong_type_coverage_rejected(self):
        with self.assertRaisesRegex(PairedEstimatorError, "ArchiveCoverageResult"):
            estimate_paired_blocks(_artifact(), object(), object(), independent_units_attested=True)


if __name__ == "__main__":
    unittest.main()
