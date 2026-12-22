import unittest
from dataclasses import replace

from search.engine.canonical import digest
from search.pilot_a.block_analysis import (
    BLOCK_ANALYSIS_SCHEMA,
    PAIR_OUTCOME_SCHEMA,
    RUN_STATUSES,
    BlockAnalysisArtifact,
    BlockAnalysisError,
    DenominatorPolicy,
    PairedOutcome,
    block_analysis_from_canonical,
)


DIGEST_A = digest({"source": "a"})
DIGEST_B = digest({"source": "b"})
UNCERTAINTY_DIGEST = digest({"uncertainty": "declared"})
MANIFEST_DIGEST = digest({"manifest": "v1"})
ARCHIVE_DIGEST = digest({"archive": "v1"})


def _policy():
    return DenominatorPolicy(
        mode="failure-inclusive-v1",
        status_actions={status: ("include" if status == "completed" else "report_only") for status in RUN_STATUSES},
        missing_pair_action="block",
    )


def _pair(*, block_id="block-1", status_a="completed", status_b="completed", outcome_a=0.8, outcome_b=0.6, included=True, exclusion_reason=None):
    return PairedOutcome(
        independent_unit="target_block",
        block_id=block_id,
        method_a="method-a",
        method_b="method-b",
        candidate_a_id="candidate-a",
        candidate_b_id="candidate-b",
        status_a=status_a,
        status_b=status_b,
        outcome_a=outcome_a,
        outcome_b=outcome_b,
        source_record_digest_a=DIGEST_A,
        source_record_digest_b=DIGEST_B,
        source_receipt_digest_a=(DIGEST_A if status_a == "completed" else None),
        source_receipt_digest_b=(DIGEST_B if status_b == "completed" else None),
        source_output_digest_a=(digest({"output": "a"}) if status_a == "completed" else None),
        source_output_digest_b=(digest({"output": "b"}) if status_b == "completed" else None),
        evaluator_receipt_digest_a=digest({"evaluator": "a", "block": block_id}),
        evaluator_receipt_digest_b=digest({"evaluator": "b", "block": block_id}),
        evaluator_protocol_digest_a=digest({"protocol": "v1"}),
        evaluator_protocol_digest_b=digest({"protocol": "v1"}),
        included=included,
        exclusion_reason=exclusion_reason,
    )


def _artifact(*pairs):
    return BlockAnalysisArtifact(
        analysis_id="analysis-1",
        independent_unit="target_block",
        metric_id="confirmed-reliability",
        method_a="method-a",
        method_b="method-b",
        effect_sign="a_minus_b",
        equivalence_margin=0.1,
        uncertainty_method="paired-sign-interval-v1",
        uncertainty_digest=UNCERTAINTY_DIGEST,
        denominator_policy=_policy(),
        manifest_digest=MANIFEST_DIGEST,
        archive_digest=ARCHIVE_DIGEST,
        pairs=tuple(pairs or (_pair(),)),
    )


class BlockAnalysisTests(unittest.TestCase):
    def test_valid_artifact_round_trip(self):
        artifact = _artifact()
        value = artifact.to_canonical()
        self.assertEqual(value["schema"], BLOCK_ANALYSIS_SCHEMA)
        self.assertEqual(value["pairs"][0]["schema"], PAIR_OUTCOME_SCHEMA)
        self.assertEqual(value["analysisDigest"], artifact.analysis_digest)
        parsed = block_analysis_from_canonical(value)
        self.assertEqual(parsed, artifact)
        self.assertEqual(parsed.to_canonical(), value)

    def test_family_map_digest_is_bound_by_analysis_digest(self):
        artifact = replace(_artifact(), family_map_digest=digest({"families": ["family-a"]}))
        value = artifact.to_canonical()
        self.assertEqual(value["familyMapDigest"], artifact.family_map_digest)
        self.assertEqual(block_analysis_from_canonical(value), artifact)
        value["familyMapDigest"] = digest({"families": ["family-b"]})
        with self.assertRaisesRegex(BlockAnalysisError, "analysisDigest does not bind"):
            block_analysis_from_canonical(value)

    def test_missing_independent_unit_is_rejected(self):
        value = _artifact().to_canonical()
        del value["independentUnit"]
        with self.assertRaisesRegex(BlockAnalysisError, "missing field.*independentUnit"):
            block_analysis_from_canonical(value)

    def test_unknown_failure_status_or_missing_policy_status_is_rejected(self):
        value = _artifact().to_canonical()
        del value["denominatorPolicy"]["statusActions"]["blocked"]
        with self.assertRaisesRegex(BlockAnalysisError, "missing statuses"):
            block_analysis_from_canonical(value)

        value = _artifact().to_canonical()
        value["denominatorPolicy"]["statusActions"]["new_status"] = "include"
        with self.assertRaisesRegex(BlockAnalysisError, "unknown statuses"):
            block_analysis_from_canonical(value)

    def test_duplicate_block_id_is_rejected(self):
        with self.assertRaisesRegex(BlockAnalysisError, "duplicate blockId"):
            _artifact(_pair(block_id="same"), _pair(block_id="same"))

    def test_method_or_independent_unit_mismatch_is_rejected(self):
        pair = _pair()
        mismatched_method = PairedOutcome(
            independent_unit=pair.independent_unit,
            block_id=pair.block_id,
            method_a="other-method",
            method_b=pair.method_b,
            candidate_a_id=pair.candidate_a_id,
            candidate_b_id=pair.candidate_b_id,
            status_a=pair.status_a,
            status_b=pair.status_b,
            outcome_a=pair.outcome_a,
            outcome_b=pair.outcome_b,
            source_record_digest_a=pair.source_record_digest_a,
            source_record_digest_b=pair.source_record_digest_b,
            source_receipt_digest_a=pair.source_receipt_digest_a,
            source_receipt_digest_b=pair.source_receipt_digest_b,
            source_output_digest_a=pair.source_output_digest_a,
            source_output_digest_b=pair.source_output_digest_b,
            evaluator_receipt_digest_a=pair.evaluator_receipt_digest_a,
            evaluator_receipt_digest_b=pair.evaluator_receipt_digest_b,
            evaluator_protocol_digest_a=pair.evaluator_protocol_digest_a,
            evaluator_protocol_digest_b=pair.evaluator_protocol_digest_b,
            included=pair.included,
            exclusion_reason=pair.exclusion_reason,
        )
        with self.assertRaisesRegex(BlockAnalysisError, "pair methods disagree"):
            _artifact(mismatched_method)

        mismatched_unit = PairedOutcome(
            independent_unit="tetrad",
            block_id=pair.block_id,
            method_a=pair.method_a,
            method_b=pair.method_b,
            candidate_a_id=pair.candidate_a_id,
            candidate_b_id=pair.candidate_b_id,
            status_a=pair.status_a,
            status_b=pair.status_b,
            outcome_a=pair.outcome_a,
            outcome_b=pair.outcome_b,
            source_record_digest_a=pair.source_record_digest_a,
            source_record_digest_b=pair.source_record_digest_b,
            source_receipt_digest_a=pair.source_receipt_digest_a,
            source_receipt_digest_b=pair.source_receipt_digest_b,
            source_output_digest_a=pair.source_output_digest_a,
            source_output_digest_b=pair.source_output_digest_b,
            evaluator_receipt_digest_a=pair.evaluator_receipt_digest_a,
            evaluator_receipt_digest_b=pair.evaluator_receipt_digest_b,
            evaluator_protocol_digest_a=pair.evaluator_protocol_digest_a,
            evaluator_protocol_digest_b=pair.evaluator_protocol_digest_b,
            included=pair.included,
            exclusion_reason=pair.exclusion_reason,
        )
        with self.assertRaisesRegex(BlockAnalysisError, "independentUnit disagrees"):
            _artifact(mismatched_unit)

    def test_completed_outcome_must_be_numeric_and_failed_outcome_null(self):
        value = _artifact().to_canonical()
        value["pairs"][0]["outcomeA"] = None
        value["analysisDigest"] = _artifact().analysis_digest
        with self.assertRaisesRegex(BlockAnalysisError, "required for completed"):
            block_analysis_from_canonical(value)

        value = _artifact(_pair(status_a="failed", outcome_a=None, included=False, exclusion_reason="failed run")).to_canonical()
        value["pairs"][0]["outcomeA"] = 0.2
        value["analysisDigest"] = _artifact(_pair(status_a="failed", outcome_a=None, included=False, exclusion_reason="failed run")).analysis_digest
        with self.assertRaisesRegex(BlockAnalysisError, "must be null"):
            block_analysis_from_canonical(value)

    def test_provenance_fields_are_required_and_failure_output_is_null(self):
        value = _artifact().to_canonical()
        del value["pairs"][0]["evaluatorProtocolDigestA"]
        with self.assertRaisesRegex(BlockAnalysisError, "missing field.*evaluatorProtocolDigestA"):
            block_analysis_from_canonical(value)

        failed = _artifact(_pair(status_a="failed", outcome_a=None, included=False, exclusion_reason="failed run"))
        value = failed.to_canonical()
        value["pairs"][0]["sourceOutputDigestA"] = DIGEST_A
        with self.assertRaisesRegex(BlockAnalysisError, "sourceOutputDigestA.*null"):
            block_analysis_from_canonical(value)

    def test_included_pair_must_match_denominator_policy_actions(self):
        policy = DenominatorPolicy(
            mode="failure-inclusive-v1",
            status_actions={status: ("report_only" if status == "completed" else "include") for status in RUN_STATUSES},
            missing_pair_action="block",
        )
        with self.assertRaisesRegex(BlockAnalysisError, "denominatorPolicy action 'include'"):
            BlockAnalysisArtifact(
                analysis_id="analysis-1",
                independent_unit="target_block",
                metric_id="confirmed-reliability",
                method_a="method-a",
                method_b="method-b",
                effect_sign="a_minus_b",
                equivalence_margin=0.1,
                uncertainty_method="paired-sign-interval-v1",
                uncertainty_digest=UNCERTAINTY_DIGEST,
                denominator_policy=policy,
                manifest_digest=MANIFEST_DIGEST,
                archive_digest=ARCHIVE_DIGEST,
                pairs=(_pair(),),
            )

    def test_included_pair_cannot_contain_failure_status(self):
        with self.assertRaisesRegex(BlockAnalysisError, "included pairs require completed"):
            _pair(status_a="blocked", outcome_a=None, included=True)

    def test_excluded_pair_requires_reason(self):
        with self.assertRaisesRegex(BlockAnalysisError, "excluded pairs require"):
            _pair(status_a="failed", outcome_a=None, included=False, exclusion_reason=None)

    def test_tampered_analysis_digest_is_rejected(self):
        value = _artifact().to_canonical()
        value["metricId"] = "different-metric"
        with self.assertRaisesRegex(BlockAnalysisError, "analysisDigest does not bind"):
            block_analysis_from_canonical(value)

    def test_unknown_fields_are_rejected(self):
        value = _artifact().to_canonical()
        value["unexpected"] = True
        with self.assertRaisesRegex(BlockAnalysisError, "unknown field"):
            block_analysis_from_canonical(value)

        value = _artifact().to_canonical()
        value["pairs"][0]["unexpected"] = True
        with self.assertRaisesRegex(BlockAnalysisError, "unknown field"):
            block_analysis_from_canonical(value)

    def test_pair_reordering_is_rejected_as_noncanonical(self):
        artifact = _artifact(_pair(block_id="a"), _pair(block_id="b"))
        value = artifact.to_canonical()
        value["pairs"] = list(reversed(value["pairs"]))
        value["analysisDigest"] = artifact.analysis_digest
        with self.assertRaisesRegex(BlockAnalysisError, "analysisDigest does not bind|not in canonical form"):
            block_analysis_from_canonical(value)

    def test_analysis_digest_property_is_direct_digest(self):
        artifact = _artifact()
        self.assertEqual(artifact.analysis_digest, digest(artifact.to_canonical(include_digest=False)))


if __name__ == "__main__":
    unittest.main()
