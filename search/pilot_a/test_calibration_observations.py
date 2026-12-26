import copy
import unittest

from search.engine.canonical import digest
from search.pilot_a.calibration_analysis import analyze_calibration_rows
from search.pilot_a.calibration_observations import (
    CalibrationEvaluatorReceipt,
    CalibrationObservationArtifact,
    CalibrationObservationError,
    OBSERVATION_ARTIFACT_SCHEMA,
    SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST,
    calibration_observations_from_canonical,
    evaluator_receipt_from_canonical,
)
from search.pilot_a.manifest import BudgetVector
from search.pilot_a.paired import MethodRunRecord, PairedArchive
from search.pilot_a.synthetic_calibration import build_synthetic_calibration_bundle


class CalibrationObservationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = build_synthetic_calibration_bundle()
        cls.targets = {target.calibration_class: target.target_id for target in cls.bundle.targets}
        cls.manifest_digest = digest({"syntheticManifest": cls.bundle.digest})
        cls.budget = BudgetVector(1, 2, 3, 10, 10, 1, 0)

    def _archive_and_artifact(self):
        records = []
        receipts = []
        for target_class, target_id in self.targets.items():
            for method in ("raw-coordinate", "readable-search"):
                status = "blocked" if target_class == "semantic" and method == "readable-search" else "completed"
                source_digest = digest({"source": target_id, "method": method}) if status == "completed" else None
                record = MethodRunRecord(
                    manifest_digest=self.manifest_digest,
                    method_id=method,
                    target_id=target_id,
                    model_id="synthetic-fixture-only",
                    model_revision="fixture-r0",
                    seed="seed-a",
                    access_tier="black_box",
                    budget=self.budget,
                    status=status,
                    request_digest=digest({"target": target_id, "method": method}),
                    receipt_digest=source_digest,
                    failure_code="fixture_unavailable" if status == "blocked" else None,
                )
                records.append(record)
                receipts.append(CalibrationEvaluatorReceipt(
                    record_id=record.record_id,
                    source_receipt_digest=record.receipt_digest,
                    status=record.status,
                    reliable=(method == "raw-coordinate") if status == "completed" else None,
                    prompt_length_tokens=(5 if method == "raw-coordinate" else 3) if status == "completed" else None,
                    source_output_digest=(digest({"output": target_id, "method": method}) if status == "completed" else None),
                    evaluator_protocol_digest=SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST,
                    phase="discovery",
                    target_class=target_class,
                    length_stratum="short",
                    target_block=f"block-{target_class}",
                ))
        archive = PairedArchive(self.manifest_digest, tuple(records))
        artifact = CalibrationObservationArtifact.for_archive(archive)
        for record, receipt in zip(records, receipts):
            artifact = artifact.append(record, receipt)
        return archive, artifact

    @staticmethod
    def _replace_receipt(value, index, **changes):
        changed = copy.deepcopy(value)
        old_digest = changed["rows"][index]["evaluatorReceiptDigest"]
        receipt_index = next(
            pos for pos, receipt in enumerate(changed["evaluatorReceipts"])
            if digest(receipt) == old_digest
        )
        changed_receipt = changed["evaluatorReceipts"][receipt_index]
        changed_receipt.update(changes)
        new_digest = digest(changed_receipt)
        changed["rows"][index]["evaluatorReceiptDigest"] = new_digest
        if "sourceReceiptDigest" in changes:
            changed["rows"][index]["sourceReceiptDigest"] = changes["sourceReceiptDigest"]
        if "sourceOutputDigest" in changes:
            changed["rows"][index]["sourceOutputDigest"] = changes["sourceOutputDigest"]
        if "evaluatorProtocolDigest" in changes:
            changed["rows"][index]["evaluatorProtocolDigest"] = changes["evaluatorProtocolDigest"]
        return changed

    def test_round_trip_binds_all_archive_rows_and_keeps_synthetic_analysis_scope(self):
        archive, artifact = self._archive_and_artifact()
        parsed = calibration_observations_from_canonical(artifact.to_canonical(), archive=archive)

        self.assertEqual(parsed.archive_digest, archive.digest)
        self.assertEqual(parsed.artifact_digest, artifact.digest)
        self.assertEqual(len(parsed.observations), len(archive.records))
        records_by_id = {record.record_id: record for record in archive.records}
        for observation in parsed.observations:
            self.assertEqual(
                observation.source_receipt_digest,
                records_by_id[observation.record_id].receipt_digest,
            )
            self.assertEqual(observation.status, records_by_id[observation.record_id].status)
            self.assertEqual(observation.evaluator_protocol_digest, SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST)
        self.assertTrue(all(
            item.record_id in {record.record_id for record in archive.records}
            for item in parsed.observations
        ))
        self.assertEqual(len(parsed.analysis_rows), 4)
        self.assertEqual(
            (parsed.analysis_rows[0].reliable, parsed.analysis_rows[0].length_tokens),
            (True, 5),
        )
        self.assertEqual(
            (parsed.analysis_rows[1].reliable, parsed.analysis_rows[1].length_tokens),
            (False, 3),
        )
        result = analyze_calibration_rows(parsed.analysis_rows)
        self.assertFalse(result["scientificUse"])
        self.assertEqual(result["purpose"], "synthetic calibration smoke only")
        self.assertEqual(result["inputRows"], 4)
        self.assertEqual(
            {item["targetClass"] for item in result["frontiers"] if item["points"]},
            {"exact", "semantic"},
        )
        blocked = next(
            item for item in result["coverage"]
            if item["targetClass"] == "semantic" and item["methodId"] == "readable-search"
        )
        self.assertEqual((blocked["blocked"], blocked["unavailable"]), (1, 1))

    def test_append_is_immutable_and_keeps_archive_binding(self):
        archive, artifact = self._archive_and_artifact()
        first = CalibrationObservationArtifact.for_archive(archive)
        record = archive.records[0]
        target_class = next(key for key, value in self.targets.items() if value == record.target_id)
        receipt = CalibrationEvaluatorReceipt(
            record_id=record.record_id,
            source_receipt_digest=record.receipt_digest,
            status=record.status,
            reliable=True,
            prompt_length_tokens=5,
            source_output_digest=digest({"output": record.target_id, "method": record.method_id}),
            evaluator_protocol_digest=SYNTHETIC_EVALUATOR_PROTOCOL_DIGEST,
            phase="discovery",
            target_class=target_class,
            length_stratum="short",
            target_block="block-exact",
        )
        second = first.append(record, receipt)

        self.assertEqual(first.rows, ())
        self.assertEqual(second.archive_digest, archive.digest)
        self.assertEqual(second.calibration_digest, artifact.calibration_digest)
        self.assertEqual(len(artifact.rows), len(archive.records))

    def test_rejects_archive_digest_and_record_coverage_mismatch(self):
        archive, artifact = self._archive_and_artifact()
        value = artifact.to_canonical()
        wrong_archive = PairedArchive(archive.manifest_digest, archive.records[:-1])
        with self.assertRaisesRegex(CalibrationObservationError, "archiveDigest"):
            calibration_observations_from_canonical(value, archive=wrong_archive)

        wrong_calibration = copy.deepcopy(artifact.to_canonical())
        wrong_calibration["calibrationDigest"] = digest({"calibration": "other"})
        with self.assertRaisesRegex(CalibrationObservationError, "calibrationDigest"):
            calibration_observations_from_canonical(wrong_calibration, archive=archive)

        value["rows"].pop()
        value["evaluatorReceipts"].pop()
        with self.assertRaisesRegex(CalibrationObservationError, "every archive record"):
            calibration_observations_from_canonical(value, archive=archive)

    def test_rejects_source_digest_and_archive_status_mismatch(self):
        archive, artifact = self._archive_and_artifact()
        value = artifact.to_canonical()
        wrong_source = digest({"wrong": "source"})
        value = self._replace_receipt(value, 0, sourceReceiptDigest=wrong_source)
        with self.assertRaisesRegex(CalibrationObservationError, "sourceReceiptDigest disagrees with archive"):
            calibration_observations_from_canonical(value, archive=archive)

        value = artifact.to_canonical()
        value = self._replace_receipt(
            value,
            0,
            status="failed",
            reliability=None,
            promptLengthTokens=None,
            sourceOutputDigest=None,
        )
        with self.assertRaisesRegex(CalibrationObservationError, "status disagrees with archive"):
            calibration_observations_from_canonical(value, archive=archive)

        value = artifact.to_canonical()
        value["rows"][0]["sourceOutputDigest"] = digest({"wrong": "output"})
        with self.assertRaisesRegex(CalibrationObservationError, "link disagrees"):
            calibration_observations_from_canonical(value, archive=archive)

        value = artifact.to_canonical()
        value["rows"][0]["evaluatorProtocolDigest"] = digest({"wrong": "protocol"})
        with self.assertRaisesRegex(CalibrationObservationError, "link disagrees"):
            calibration_observations_from_canonical(value, archive=archive)

    def test_rejects_target_class_mismatch_and_unstable_target_block(self):
        archive, artifact = self._archive_and_artifact()
        value = self._replace_receipt(artifact.to_canonical(), 0, targetClass="semantic")
        with self.assertRaisesRegex(CalibrationObservationError, "targetClass disagrees"):
            calibration_observations_from_canonical(value, archive=archive)

        value = artifact.to_canonical()
        # The first two rows are the two methods for the same exact target.
        value = self._replace_receipt(value, 1, targetBlock="other-block")
        with self.assertRaisesRegex(CalibrationObservationError, "targetBlock must be stable"):
            calibration_observations_from_canonical(value, archive=archive)

    def test_evaluator_receipt_schema_rejects_bad_status_metrics_phase_and_block(self):
        _, artifact = self._archive_and_artifact()
        base = artifact.evaluator_receipts[0].to_canonical()
        bad_values = (
            ({"sourceReceiptDigest": None}, "require sourceReceiptDigest"),
            ({"sourceOutputDigest": None}, "require sourceOutputDigest"),
            ({"evaluatorProtocolDigest": digest({"protocol": "wrong"})}, "disagrees with synthetic protocol"),
            ({"phase": "ranking"}, "phase"),
            ({"reliability": 1}, "boolean reliability"),
            ({"promptLengthTokens": True}, "promptLengthTokens"),
            ({"promptLengthTokens": -1}, "promptLengthTokens"),
            ({"targetBlock": ""}, "targetBlock"),
            ({"lengthStratum": ""}, "lengthStratum"),
        )
        for updates, expected in bad_values:
            with self.subTest(updates=updates):
                value = {**base, **updates}
                with self.assertRaisesRegex(CalibrationObservationError, expected):
                    evaluator_receipt_from_canonical(value)

    def test_incomplete_receipt_requires_null_metrics(self):
        _, artifact = self._archive_and_artifact()
        completed = next(receipt for receipt in artifact.evaluator_receipts if receipt.status == "completed")
        value = completed.to_canonical()
        value["status"] = "blocked"
        with self.assertRaisesRegex(CalibrationObservationError, "incomplete evaluator receipts"):
            evaluator_receipt_from_canonical(value)

    def test_closed_schema_rejects_unknown_fields(self):
        archive, artifact = self._archive_and_artifact()
        value = artifact.to_canonical()
        self.assertEqual(value["schema"], OBSERVATION_ARTIFACT_SCHEMA)
        self.assertIs(value["scientificUse"], False)
        self.assertEqual(value["purpose"], "synthetic calibration smoke only")
        value["extra"] = "not allowed"
        with self.assertRaisesRegex(CalibrationObservationError, "unknown field"):
            calibration_observations_from_canonical(value, archive=archive)

        for field, wrong_value in (("scientificUse", True), ("purpose", "scientific benchmark")):
            with self.subTest(field=field):
                invalid = artifact.to_canonical()
                invalid[field] = wrong_value
                with self.assertRaisesRegex(CalibrationObservationError, "artifact\\.(scientificUse|purpose)"):
                    calibration_observations_from_canonical(invalid, archive=archive)


if __name__ == "__main__":
    unittest.main()
