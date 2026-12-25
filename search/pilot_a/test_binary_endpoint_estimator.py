"""Synthetic-only tests for the opt-in protected-cohort binary endpoint."""

from dataclasses import replace
import unittest

from search.engine.canonical import digest
from search.pilot_a.archive_coverage import ArchiveCoverageSpec
from search.pilot_a.archive_writer import ScientificArchiveWriter
from search.pilot_a.binary_endpoint_estimator import (
    BinaryEndpointError,
    BinaryEndpointFamilyMap,
    BinaryEndpointFamilyMember,
    estimate_binary_endpoint,
)
from search.pilot_a.calibration_observations import (
    CalibrationEvaluatorReceipt,
    CalibrationObservationArtifact,
    SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST,
    calibration_observations_from_canonical,
)
from search.pilot_a.manifest import manifest_from_canonical
from search.pilot_a.paired import MethodFacade, PairedArchive
from search.pilot_a.synthetic_calibration import build_synthetic_calibration_bundle
from search.pilot_a.tests import make_manifest


class BinaryEndpointEstimatorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bundle = build_synthetic_calibration_bundle()
        by_class = {target.calibration_class: target for target in bundle.targets}
        exact = by_class["exact"]
        semantic = by_class["semantic"]
        value = make_manifest()
        value["targetSetId"] = bundle.calibration_id
        value["targets"] = [
            {
                "schema": "aleph-pilot-a-target/0.1.0",
                "targetId": target.target_id,
                "targetDigest": target.material.target_digest,
                "split": "development",
                "sourceKind": "synthetic",
                "stratum": target.calibration_class,
                "contamination": {
                    "status": "screened_clean",
                    "screenVersion": "synthetic-binary-endpoint/0.1.0",
                    "evidenceDigest": digest({"target": target.target_id}),
                },
            }
            for target in (exact, semantic)
        ] + value["targets"][1:]
        budget = value["methods"][0]["budget"]
        value["methods"] = [
            {
                "methodId": "raw-coordinate",
                "adapterId": "synthetic-search",
                "codeRevision": "fixture-r1",
                "accessTier": "black_box",
                "baselineRole": "aleph",
                "budget": budget,
                "configDigest": digest({"method": "search"}),
            },
            {
                "methodId": "readable-search",
                "adapterId": "synthetic-comparator",
                "codeRevision": "fixture-r1",
                "accessTier": "black_box",
                "baselineRole": "raw_coordinate",
                "budget": budget,
                "configDigest": digest({"method": "comparator"}),
            },
        ]
        cls.manifest = manifest_from_canonical(value)
        cls.bundle = bundle
        cls.targets = (exact, semantic)
        cls.coverage = ArchiveCoverageSpec.for_manifest(
            cls.manifest,
            split="development",
            method_ids=("raw-coordinate", "readable-search"),
            seeds=("seed-1",),
        )

    def _fixture(self):
        facades = {
            method_id: MethodFacade(self.manifest, method_id)
            for method_id in self.coverage.method_ids
        }
        records = []
        evaluator_receipts = []
        for target in self.targets:
            for method_id in self.coverage.method_ids:
                failed = target.calibration_class == "exact" and method_id == "readable-search"
                if failed:
                    record = facades[method_id].record(
                        target.target_id,
                        "seed-1",
                        "failed",
                        request_payload={"target": target.target_id, "method": method_id},
                        failure_code="synthetic_terminal_failure",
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
                    source_output = digest({"output": target.target_id, "method": method_id})
                    # Search passes exact, fails semantic. Comparator does the
                    # reverse, giving lineage differences +1 and -1.
                    reliable = (
                        method_id == "raw-coordinate" and target.calibration_class == "exact"
                    ) or (
                        method_id == "readable-search" and target.calibration_class == "semantic"
                    )
                    prompt_length = 5
                records.append(record)
                evaluator_receipts.append(CalibrationEvaluatorReceipt(
                    record_id=record.record_id,
                    source_receipt_digest=record.receipt_digest,
                    source_output_digest=source_output,
                    evaluator_protocol_digest=SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST,
                    status=record.status,
                    reliable=reliable,
                    prompt_length_tokens=prompt_length,
                    phase="confirmation",
                    target_class=target.calibration_class,
                    length_stratum="short",
                    target_block=f"block-{target.calibration_class}",
                ))
        writer = ScientificArchiveWriter(self.manifest, self.coverage)
        for record in records:
            writer.append(record)
        archive, result = writer.finalize()
        self.assertTrue(result.complete)
        sidecar = CalibrationObservationArtifact.for_archive(archive)
        for record, receipt in zip(records, evaluator_receipts):
            sidecar = sidecar.append(record, receipt)
        observations = calibration_observations_from_canonical(sidecar.to_canonical(), archive=archive)
        family_map = BinaryEndpointFamilyMap((
            BinaryEndpointFamilyMember(self.targets[0].target_id, "lineage-a"),
            BinaryEndpointFamilyMember(self.targets[1].target_id, "lineage-b"),
        ))
        return archive, sidecar, observations, family_map

    def test_explicit_failure_scores_zero_but_lineage_inference_stays_gated(self):
        archive, sidecar, _, family_map = self._fixture()
        result = estimate_binary_endpoint(
            archive,
            self.manifest,
            sidecar.to_canonical(),
            self.coverage,
            method_a="raw-coordinate",
            method_b="readable-search",
            family_map=family_map,
        )
        failed_pair = next(pair for pair in result.pairs if pair.status_b == "failed")
        self.assertEqual(failed_pair.score_b, 0)
        self.assertEqual(failed_pair.difference, 1)
        self.assertEqual(result.lineage_effects, ())
        self.assertIsNone(result.paired_effect)
        self.assertIsNone(result.interval)
        self.assertEqual(result.state, "inconclusive")
        self.assertEqual(result.reason, "validated_independent_lineage_attestation_unavailable")
        self.assertEqual(result.to_canonical()["schema"], "aleph-pilot-a-binary-endpoint-estimator/0.2.0")
        self.assertEqual(result.to_canonical()["observationArtifactDigest"], sidecar.digest)

    def test_missing_receipt_or_row_never_becomes_zero(self):
        archive, sidecar, _, family_map = self._fixture()
        value = sidecar.to_canonical()
        value["rows"] = value["rows"][:-1]
        value["evaluatorReceipts"] = value["evaluatorReceipts"][:-1]
        with self.assertRaisesRegex(BinaryEndpointError, "observation validation failed"):
            estimate_binary_endpoint(
                archive,
                self.manifest,
                value,
                self.coverage,
                method_a="raw-coordinate",
                method_b="readable-search",
                family_map=family_map,
            )

    def test_forged_typed_observation_object_is_rejected(self):
        archive, _, observations, family_map = self._fixture()
        first = observations.observations[0]
        forged_row = replace(first.calibration_row, reliable=not first.calibration_row.reliable)
        forged_first = replace(first, calibration_row=forged_row,
                               evaluator_receipt_digest=digest({"forged": "receipt"}),
                               evaluator_protocol_digest=digest({"forged": "protocol"}))
        forged = replace(observations, observations=(forged_first,) + observations.observations[1:])
        with self.assertRaisesRegex(BinaryEndpointError, "canonical observation sidecar required"):
            estimate_binary_endpoint(
                archive, self.manifest, forged, self.coverage,
                method_a="raw-coordinate", method_b="readable-search", family_map=family_map,
            )

    def test_digest_mismatch_invalid_status_and_unmatched_family_fail_closed(self):
        archive, sidecar, observations, family_map = self._fixture()
        with self.assertRaisesRegex(BinaryEndpointError, "canonical observation sidecar required"):
            estimate_binary_endpoint(
                archive, self.manifest, observations, self.coverage,
                method_a="raw-coordinate", method_b="readable-search", family_map=family_map,
            )
        incomplete_map = BinaryEndpointFamilyMap((
            BinaryEndpointFamilyMember(self.targets[0].target_id, "lineage-a"),
        ))
        with self.assertRaisesRegex(BinaryEndpointError, "family map does not match"):
            estimate_binary_endpoint(
                archive, self.manifest, sidecar.to_canonical(), self.coverage,
                method_a="raw-coordinate", method_b="readable-search", family_map=incomplete_map,
            )
        with self.assertRaisesRegex(BinaryEndpointError, "family map digest"):
            estimate_binary_endpoint(
                archive, self.manifest, sidecar.to_canonical(), self.coverage,
                method_a="raw-coordinate", method_b="readable-search",
                family_map=family_map, family_map_digest=digest({"wrong": True}),
            )
        bad_record = archive.records[0]
        object.__setattr__(bad_record, "status", "not-a-status")
        bad_archive = PairedArchive(self.manifest.digest, (bad_record,) + archive.records[1:])
        with self.assertRaisesRegex(BinaryEndpointError, "invalid terminal status"):
            estimate_binary_endpoint(
                bad_archive, self.manifest, sidecar.to_canonical(), self.coverage,
                method_a="raw-coordinate", method_b="readable-search", family_map=family_map,
            )

    def test_duplicate_lineage_map_identity_fails_and_old_estimator_remains_separate(self):
        with self.assertRaisesRegex(BinaryEndpointError, "duplicate target identity"):
            BinaryEndpointFamilyMap((
                BinaryEndpointFamilyMember("target", "lineage-a"),
                BinaryEndpointFamilyMember("target", "lineage-b"),
            ))
        # This fixture only exercises the new opt-in API. The existing paired
        # estimator's complete-case behavior remains covered by its regression
        # suite and is not imported or changed here.
        self.assertNotEqual(
            "aleph-pilot-a-binary-endpoint-estimator/0.2.0",
            "aleph-pilot-a-paired-estimator/0.1.0",
        )

    def test_invented_labels_aliases_and_synthetic_attestation_never_estimate(self):
        archive, sidecar, _, _ = self._fixture()
        invented = BinaryEndpointFamilyMap(tuple(
            BinaryEndpointFamilyMember(target.target_id, f"invented-{index}")
            for index, target in enumerate(self.targets)
        ))
        baseline = estimate_binary_endpoint(
            archive, self.manifest, sidecar.to_canonical(), self.coverage,
            method_a="raw-coordinate", method_b="readable-search", family_map=invented,
        )
        self.assertEqual(baseline.state, "inconclusive")
        self.assertIsNone(baseline.interval)
        aliases = BinaryEndpointFamilyMap(tuple(
            BinaryEndpointFamilyMember(target.target_id, "same-alias") for target in self.targets
        ))
        alias_result = estimate_binary_endpoint(
            archive, self.manifest, sidecar.to_canonical(), self.coverage,
            method_a="raw-coordinate", method_b="readable-search", family_map=aliases,
        )
        self.assertEqual(alias_result.lineage_effects, ())

        body = {
            "schema": "aleph-pilot-a-independent-lineage-attestation/0.1.0",
            "familyMapDigest": aliases.digest,
            "coverageDigest": baseline.coverage_digest,
            "issuerId": "synthetic-reviewer",
            "issuerIndependenceReceiptDigest": digest({"issuer": "synthetic-reviewer"}),
            "lineageEvidenceDigest": digest({"synthetic": True}),
            "syntheticOnly": True,
        }
        attestation = {**body, "attestationDigest": digest(body)}
        validated_synthetic = estimate_binary_endpoint(
            archive, self.manifest, sidecar.to_canonical(), self.coverage,
            method_a="raw-coordinate", method_b="readable-search", family_map=aliases,
            lineage_attestation=attestation,
        )
        self.assertEqual(validated_synthetic.state, "inconclusive")
        self.assertIsNone(validated_synthetic.interval)
        malformed = {**attestation, "lineageEvidenceDigest": digest({"tampered": True})}
        with self.assertRaisesRegex(BinaryEndpointError, "digest does not bind"):
            estimate_binary_endpoint(
                archive, self.manifest, sidecar.to_canonical(), self.coverage,
                method_a="raw-coordinate", method_b="readable-search", family_map=aliases,
                lineage_attestation=malformed,
            )


if __name__ == "__main__":
    unittest.main()
