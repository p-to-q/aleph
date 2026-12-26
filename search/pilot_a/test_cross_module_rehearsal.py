"""Synthetic-only rehearsal across manifest, archive, observations, and block analysis.

This test exercises provenance plumbing without executing a model, evaluator, or
scientific analysis.  It is deliberately a fixture-level integration check.
"""

from __future__ import annotations

import copy
import unittest

from search.engine.canonical import digest
from search.pilot_a.archive_coverage import ArchiveCoverageSpec
from search.pilot_a.archive_writer import ScientificArchiveWriter
from search.pilot_a.block_analysis import (
    RUN_STATUSES,
    BlockAnalysisArtifact,
    BlockAnalysisError,
    DenominatorPolicy,
    PairedOutcome,
    block_analysis_from_canonical,
)
from search.pilot_a.calibration_observations import (
    CalibrationEvaluatorReceipt,
    CalibrationObservationError,
    CalibrationObservationArtifact,
    SYNTHETIC_RELIABILITY_METRIC_ID,
    SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST,
    calibration_observations_from_canonical,
)
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.paired import MethodFacade
from search.pilot_a.synthetic_calibration import build_synthetic_calibration_bundle
from search.pilot_a.tests import make_manifest


class CrossModuleRehearsalTests(unittest.TestCase):
    """Check only schema/provenance behavior on synthetic fixture records."""

    @classmethod
    def setUpClass(cls):
        bundle = build_synthetic_calibration_bundle()
        cls.bundle = bundle
        cls.by_class = {target.calibration_class: target for target in bundle.targets}

        # Keep the ordinary confirmation and held-out declarations from the
        # test manifest, but make every development target a real synthetic
        # calibration target so the archive and observation contracts agree.
        value = make_manifest()
        original_non_development = value["targets"][1:]
        value["targetSetId"] = bundle.calibration_id
        synthetic_targets = [
            {
                "schema": "aleph-pilot-a-target/0.1.0",
                "targetId": target.target_id,
                "targetDigest": target.material.target_digest,
                "split": "development",
                "sourceKind": "synthetic",
                "stratum": target.calibration_class,
                "contamination": {
                    "status": "screened_clean",
                    "screenVersion": "synthetic-rehearsal/0.1.0",
                    "evidenceDigest": digest({"target": target.target_id}),
                },
            }
            for target in bundle.targets
        ]
        value["targets"] = synthetic_targets + original_non_development
        budget = value["methods"][0]["budget"]
        value["methods"] = [
            {
                "methodId": "raw-coordinate",
                "adapterId": "synthetic-raw-coordinate",
                "codeRevision": "fixture-r1",
                "accessTier": "black_box",
                "baselineRole": "raw_coordinate",
                "budget": budget,
                "configDigest": digest({"method": "raw-coordinate", "fixture": True}),
            },
            {
                "methodId": "readable-search",
                "adapterId": "synthetic-readable-search",
                "codeRevision": "fixture-r1",
                "accessTier": "black_box",
                "baselineRole": "aleph",
                "budget": budget,
                "configDigest": digest({"method": "readable-search", "fixture": True}),
            },
        ]
        cls.manifest = manifest_from_canonical(value)
        cls.coverage = ArchiveCoverageSpec.for_manifest(
            cls.manifest,
            split="development",
            method_ids=("raw-coordinate", "readable-search"),
            seeds=("seed-1",),
        )

    def _build_archive_and_observations(self):
        facades = {
            method_id: MethodFacade(self.manifest, method_id)
            for method_id in self.coverage.method_ids
        }
        records = []
        receipts = []
        for target in self.bundle.targets:
            for method_id in self.coverage.method_ids:
                blocked = (
                    target.calibration_class == "semantic" and method_id == "readable-search"
                ) or target.calibration_class == "behavior"
                if blocked:
                    record = facades[method_id].record(
                        target.target_id,
                        "seed-1",
                        "blocked",
                        request_payload={"target": target.target_id, "method": method_id},
                        failure_code="synthetic_fixture_unavailable",
                    )
                    source_output = None
                    reliable = None
                    prompt_length = None
                else:
                    record = facades[method_id].record(
                        target.target_id,
                        "seed-1",
                        "completed",
                        request_payload={"target": target.target_id, "method": method_id},
                        receipt_payload={"fixture": True, "target": target.target_id, "method": method_id},
                    )
                    source_output = digest({"fixtureOutput": target.target_id, "method": method_id})
                    reliable = method_id == "raw-coordinate"
                    prompt_length = 7 if method_id == "raw-coordinate" else 5
                records.append(record)
                receipts.append(
                    CalibrationEvaluatorReceipt(
                        record_id=record.record_id,
                        source_receipt_digest=record.receipt_digest,
                        source_output_digest=source_output,
                        evaluator_protocol_digest=SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST,
                        status=record.status,
                        reliable=reliable,
                        prompt_length_tokens=prompt_length,
                        phase="discovery",
                        target_class=target.calibration_class,
                        length_stratum="short",
                        target_block=f"block-{target.calibration_class}",
                    )
                )

        writer = ScientificArchiveWriter(self.manifest, self.coverage)
        for record in records:
            writer.append(record)
        archive, coverage_result = writer.finalize()
        self.assertTrue(coverage_result.complete)
        self.assertEqual(coverage_result.expected_records, 6)

        artifact = CalibrationObservationArtifact.for_archive(archive)
        for record, receipt in zip(records, receipts):
            artifact = artifact.append(record, receipt)
        parsed = calibration_observations_from_canonical(artifact.to_canonical(), archive=archive)
        return archive, artifact, parsed

    def test_manifest_archive_observation_rehearsal_preserves_completed_and_blocked_rows(self):
        archive, artifact, parsed = self._build_archive_and_observations()

        self.assertEqual(len(archive.records), 6)
        self.assertEqual(len(parsed.observations), 6)
        self.assertEqual(len(parsed.analysis_rows), 4)
        statuses = [observation.status for observation in parsed.observations]
        self.assertEqual(statuses.count("completed"), 3)
        self.assertEqual(statuses.count("blocked"), 3)
        for observation in parsed.observations:
            if observation.status == "blocked":
                self.assertIsNone(observation.source_output_digest)
                self.assertIsNone(observation.calibration_row.reliable if observation.calibration_row else None)

        self.assertFalse(artifact.to_canonical()["scientificUse"])
        self.assertEqual(artifact.to_canonical()["purpose"], "synthetic calibration smoke only")

    def test_observation_record_and_source_links_fail_closed_when_cross_bound(self):
        archive, artifact, _ = self._build_archive_and_observations()
        value = artifact.to_canonical()
        value["rows"][0]["recordId"] = archive.records[1].record_id
        with self.assertRaisesRegex(CalibrationObservationError, "duplicate recordId|link disagrees"):
            calibration_observations_from_canonical(value, archive=archive)

        value = artifact.to_canonical()
        value["rows"][0]["sourceReceiptDigest"] = digest({"wrong": "receipt"})
        with self.assertRaisesRegex(CalibrationObservationError, "sourceReceiptDigest disagrees with archive|link disagrees"):
            calibration_observations_from_canonical(value, archive=archive)

        value = artifact.to_canonical()
        value["archiveDigest"] = digest({"wrong": "archive"})
        with self.assertRaisesRegex(CalibrationObservationError, "archiveDigest"):
            calibration_observations_from_canonical(value, archive=archive)

    def _block_artifact(self, archive, parsed):
        by_target_method = {
            (row.calibration_row.target_id, row.calibration_row.method_id): row
            for row in parsed.observations
            if row.calibration_row is not None
        }
        exact = self.by_class["exact"].target_id
        semantic = self.by_class["semantic"].target_id
        raw_exact = by_target_method[(exact, "raw-coordinate")]
        readable_exact = by_target_method[(exact, "readable-search")]
        raw_semantic = by_target_method[(semantic, "raw-coordinate")]
        readable_semantic = next(
            row for row in parsed.observations
            if row.record_id in {record.record_id for record in archive.records}
            and row.status == "blocked"
            and row.record_id == next(
                record.record_id for record in archive.records
                if record.target_id == semantic and record.method_id == "readable-search"
            )
        )

        def pair(a, b, *, block_id, included, exclusion_reason=None):
            return PairedOutcome(
                independent_unit="target_block",
                block_id=block_id,
                method_a="raw-coordinate",
                method_b="readable-search",
                candidate_a_id=a.record_id,
                candidate_b_id=b.record_id,
                status_a=a.status,
                status_b=b.status,
                outcome_a=(1.0 if a.status == "completed" and a.calibration_row.reliable else 0.0) if a.status == "completed" else None,
                outcome_b=(1.0 if b.status == "completed" and b.calibration_row.reliable else 0.0) if b.status == "completed" else None,
                source_record_digest_a=a.record_id,
                source_record_digest_b=b.record_id,
                source_receipt_digest_a=a.source_receipt_digest,
                source_receipt_digest_b=b.source_receipt_digest,
                source_output_digest_a=a.source_output_digest,
                source_output_digest_b=b.source_output_digest,
                evaluator_receipt_digest_a=a.evaluator_receipt_digest,
                evaluator_receipt_digest_b=b.evaluator_receipt_digest,
                evaluator_protocol_digest_a=a.evaluator_protocol_digest,
                evaluator_protocol_digest_b=b.evaluator_protocol_digest,
                included=included,
                exclusion_reason=exclusion_reason,
            )

        policy = DenominatorPolicy(
            mode="failure-inclusive-rehearsal-v1",
            status_actions={status: ("include" if status == "completed" else "report_only") for status in RUN_STATUSES},
            missing_pair_action="block",
        )
        return BlockAnalysisArtifact(
            analysis_id="synthetic-cross-module-rehearsal-v1",
            independent_unit="target_block",
            metric_id=SYNTHETIC_RELIABILITY_METRIC_ID,
            method_a="raw-coordinate",
            method_b="readable-search",
            effect_sign="a_minus_b",
            equivalence_margin=0.0,
            uncertainty_method="declared-fixture-only",
            uncertainty_digest=digest({"uncertainty": "fixture-only"}),
            denominator_policy=policy,
            manifest_digest=self.manifest.digest,
            archive_digest=archive.digest,
            pairs=(
                pair(raw_exact, readable_exact, block_id="block-exact", included=True),
                pair(raw_semantic, readable_semantic, block_id="block-semantic", included=False, exclusion_reason="readable-search blocked"),
            ),
        )

    def test_block_analysis_replays_included_and_excluded_pairs_and_rejects_tamper(self):
        archive, _, parsed = self._build_archive_and_observations()
        artifact = self._block_artifact(archive, parsed)
        value = artifact.to_canonical()
        replayed = block_analysis_from_canonical(value)
        self.assertEqual(replayed, artifact)
        self.assertEqual([pair.included for pair in replayed.pairs], [True, False])
        self.assertEqual(replayed.pairs[1].status_b, "blocked")
        self.assertIsNone(replayed.pairs[1].outcome_b)
        self.assertIsNone(replayed.pairs[1].source_output_digest_b)
        self.assertTrue(replayed.pairs[1].exclusion_reason)

        tampered = copy.deepcopy(value)
        tampered["pairs"][0]["sourceRecordDigestA"] = tampered["pairs"][0]["sourceRecordDigestB"]
        with self.assertRaisesRegex(BlockAnalysisError, "analysisDigest does not bind"):
            block_analysis_from_canonical(tampered)

        tampered = copy.deepcopy(value)
        tampered["archiveDigest"] = digest({"wrong": "archive"})
        with self.assertRaisesRegex(BlockAnalysisError, "analysisDigest does not bind"):
            block_analysis_from_canonical(tampered)


if __name__ == "__main__":
    unittest.main()
